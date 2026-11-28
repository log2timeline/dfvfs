"""Helper functions for VMDK image support."""

import pyvmdk

from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import resolver


# Maximum number of parent images in a chain of differential images.
MAXIMUM_PARENT_DEPTH = 32

# Content identifier of the parent image of an image without parent image.
NO_PARENT_CONTENT_IDENTIFIER = 0xFFFFFFFF


def VMDKGetParentFilename(vmdk_handle):
    """Retrieves the filename of the parent image.

    The parent filename hint is stored in the descriptor and therefore is
    untrusted. Only the last path segment is used, so that the parent image
    is always looked up next to the descriptor.

    Args:
      vmdk_handle (pyvmdk.handle): VMDK handle.

    Returns:
      str: filename of the parent image.

    Raises:
      OSError: if the parent filename is not supported.
    """
    parent_filename = vmdk_handle.parent_filename or ""
    parent_filename = parent_filename.replace("\\", "/")
    _, _, parent_filename = parent_filename.rpartition("/")

    if parent_filename in ("", ".", "..") or ":" in parent_filename:
        raise OSError("Unsupported parent image filename.")

    return parent_filename


def VMDKHasParentImage(vmdk_handle):
    """Determines if a VMDK image has a parent image.

    Args:
      vmdk_handle (pyvmdk.handle): VMDK handle.

    Returns:
      bool: True if the VMDK image has a parent image.
    """
    return bool(
        vmdk_handle.parent_filename
        and vmdk_handle.parent_content_identifier != NO_PARENT_CONTENT_IDENTIFIER
    )


def VMDKOpenHandle(resolver_context, file_system, path_spec):
    """Opens a VMDK handle and its extent data files.

    Args:
      resolver_context (Context): resolver context.
      file_system (FileSystem): file system of the VMDK descriptor file.
      path_spec (PathSpec): path specification of the VMDK descriptor file.

    Returns:
      pyvmdk.handle: VMDK handle.

    Raises:
      OSError: if the extent data files could not be located.
      PathSpecError: if the path specification is incorrect.
    """
    location = getattr(path_spec, "location", None)
    if not location:
        raise errors.PathSpecError("Unsupported path specification without location.")

    # Note that we cannot use pyvmdk's open_extent_data_files_as_file_objects
    # function since it does not handle the file system abstraction dfVFS provides.

    file_object = resolver.Resolver.OpenFileObject(
        path_spec, resolver_context=resolver_context
    )
    vmdk_handle = pyvmdk.handle()
    vmdk_handle.open_file_object(file_object)

    location_path_segments = file_system.SplitPath(location)

    extent_data_files = []
    for extent_descriptor in iter(vmdk_handle.extent_descriptors):
        extent_data_filename = extent_descriptor.filename

        _, path_separator, filename = extent_data_filename.rpartition("/")
        if not path_separator:
            _, path_separator, filename = extent_data_filename.rpartition("\\")

        if not path_separator:
            filename = extent_data_filename

        # The last location path segment contains the extent data filename.
        # Since we want to check if the next extent data file exists we remove the
        # previous one form the path segments list and add the new filename. After
        # that the path segments list can be used to create the location string.

        location_path_segments.pop()
        location_path_segments.append(filename)
        extent_data_file_location = file_system.JoinPath(location_path_segments)

        # Note that we do not want to set the keyword arguments when not used
        # because the path specification base class will check for unused keyword
        # arguments and raise.

        kwargs = path_spec_factory.Factory.GetProperties(path_spec)

        kwargs["location"] = extent_data_file_location
        if path_spec.parent is not None:
            kwargs["parent"] = path_spec.parent

        extent_data_file_path_spec = path_spec_factory.Factory.NewPathSpec(
            path_spec.type_indicator, **kwargs
        )
        if not file_system.FileEntryExistsByPathSpec(extent_data_file_path_spec):
            if vmdk_handle.number_of_extents > 1:
                break

            if vmdk_handle.disk_type not in (
                pyvmdk.disk_types.MONOLITHIC_SPARSE,
                pyvmdk.disk_types.STREAM_OPTIMIZED,
            ):
                break

            if extent_descriptor.type != pyvmdk.extent_types.SPARSE:
                break

            # VMDK file was likely renamed.
            extent_data_file_path_spec = path_spec

        extent_data_files.append(extent_data_file_path_spec)

    if len(extent_data_files) != vmdk_handle.number_of_extents:
        vmdk_handle.close()
        raise OSError("Unable to locate all extent data files.")

    file_objects = []
    for extent_data_file_path_spec in extent_data_files:
        file_object = resolver.Resolver.OpenFileObject(
            extent_data_file_path_spec, resolver_context=resolver_context
        )
        file_objects.append(file_object)

    vmdk_handle.open_extent_data_files_as_file_objects(file_objects)

    return vmdk_handle


def _VMDKOpenParentImage(
    resolver_context, file_system, path_spec, vmdk_handle, parent_vmdk_handles, depth
):
    """Opens the parent image and the parent images of the parent image.

    Args:
      resolver_context (Context): resolver context.
      file_system (FileSystem): file system of the VMDK descriptor file.
      path_spec (PathSpec): path specification of the VMDK descriptor file.
      vmdk_handle (pyvmdk.handle): VMDK handle.
      parent_vmdk_handles (list[pyvmdk.handle]): opened parent VMDK handles,
          where newly opened parent VMDK handles are appended to.
      depth (int): depth of the parent image in the chain.

    Raises:
      OSError: if the parent image could not be opened or does not match.
      PathSpecError: if the path specification is incorrect.
    """
    if depth > MAXIMUM_PARENT_DEPTH:
        raise OSError("Parent image chain exceeds maximum depth.")

    location = getattr(path_spec, "location", None)
    if not location:
        raise errors.PathSpecError("Unsupported path specification without location.")

    parent_filename = VMDKGetParentFilename(vmdk_handle)

    location_path_segments = file_system.SplitPath(location)
    location_path_segments.pop()
    location_path_segments.append(parent_filename)
    parent_location = file_system.JoinPath(location_path_segments)

    # Note that we don't want to set the keyword arguments when not used
    # because the path specification base class will check for unused
    # keyword arguments and raise.
    kwargs = path_spec_factory.Factory.GetProperties(path_spec)

    kwargs["location"] = parent_location
    if path_spec.parent is not None:
        kwargs["parent"] = path_spec.parent

    parent_path_spec = path_spec_factory.Factory.NewPathSpec(
        path_spec.type_indicator, **kwargs
    )

    if not file_system.FileEntryExistsByPathSpec(parent_path_spec):
        raise OSError(f"Unable to locate parent image: {parent_filename:s}.")

    parent_vmdk_handle = VMDKOpenHandle(resolver_context, file_system, parent_path_spec)
    parent_vmdk_handles.append(parent_vmdk_handle)

    if vmdk_handle.parent_content_identifier != parent_vmdk_handle.content_identifier:
        raise OSError(
            f"Content identifier of parent image: {parent_filename:s} does not match."
        )

    if VMDKHasParentImage(parent_vmdk_handle):
        _VMDKOpenParentImage(
            resolver_context,
            file_system,
            parent_path_spec,
            parent_vmdk_handle,
            parent_vmdk_handles,
            depth + 1,
        )

    vmdk_handle.set_parent(parent_vmdk_handle)


def VMDKOpenParentImages(resolver_context, file_system, path_spec, vmdk_handle):
    """Opens the chain of parent images of a VMDK image, if any.

    The parent images are looked up next to the VMDK descriptor file and must
    match the parent content identifier stored in their child image.

    Args:
      resolver_context (Context): resolver context.
      file_system (FileSystem): file system of the VMDK descriptor file.
      path_spec (PathSpec): path specification of the VMDK descriptor file.
      vmdk_handle (pyvmdk.handle): VMDK handle.

    Returns:
      list[pyvmdk.handle]: opened parent VMDK handles, which the caller must
          close after closing the VMDK handle, or an empty list if the VMDK
          image has no parent image.

    Raises:
      OSError: if a parent image could not be opened or does not match.
      PathSpecError: if the path specification is incorrect.
    """
    parent_vmdk_handles = []

    if VMDKHasParentImage(vmdk_handle):
        try:
            _VMDKOpenParentImage(
                resolver_context,
                file_system,
                path_spec,
                vmdk_handle,
                parent_vmdk_handles,
                1,
            )

        except (OSError, errors.PathSpecError):
            for parent_vmdk_handle in parent_vmdk_handles:
                parent_vmdk_handle.close()

            raise

    return parent_vmdk_handles
