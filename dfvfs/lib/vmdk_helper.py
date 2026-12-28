"""Helper functions for VMDK image support."""

import pyvmdk

from dfvfs.lib import errors
from dfvfs.lib import image_helper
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
    return image_helper.SanitizeImageFilename(
        vmdk_handle.parent_filename,
        error_message="Unsupported parent image filename.",
    )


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
      AccessError: if the access to open a file was denied.
      BackEndError: if an extent data file cannot be opened.
      MountPointError: if a mount point cannot be resolved.
      OSError: if the extent data files could not be located.
      PathSpecError: if the path specification is incorrect.
      ValueError: if an argument value is invalid.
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

    try:
        extent_data_files = []
        for extent_descriptor in iter(vmdk_handle.extent_descriptors):
            filename = image_helper.SanitizeImageFilename(
                extent_descriptor.filename,
                error_message="Unsupported extent data filename.",
            )
            extent_data_file_path_spec = image_helper.NewSiblingPathSpec(
                file_system, path_spec, sibling_filename=filename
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
            raise OSError("Unable to locate all extent data files.")

        file_objects = []
        for extent_data_file_path_spec in extent_data_files:
            file_object = resolver.Resolver.OpenFileObject(
                extent_data_file_path_spec, resolver_context=resolver_context
            )
            file_objects.append(file_object)

        vmdk_handle.open_extent_data_files_as_file_objects(file_objects)
    except (
        errors.AccessError,
        errors.BackEndError,
        errors.MountPointError,
        errors.PathSpecError,
        OSError,
        ValueError,
    ):
        vmdk_handle.close()
        raise

    return vmdk_handle


def _VMDKOpenParentImage(
    resolver_context,
    file_system,
    path_spec,
    vmdk_handle,
    parent_vmdk_handles,
    depth,
    visited_locations=None,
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
      visited_locations (Optional[set[str]]): locations already visited in
          the parent image chain.

    Raises:
      OSError: if the parent image could not be opened, contains a cycle, or
          does not match.
      PathSpecError: if the path specification is incorrect.
    """
    if depth > MAXIMUM_PARENT_DEPTH:
        raise OSError("Parent image chain exceeds maximum depth.")

    location = getattr(path_spec, "location", None)
    if not location:
        raise errors.PathSpecError("Unsupported path specification without location.")

    if visited_locations is None:
        visited_locations = {location}

    parent_filename = VMDKGetParentFilename(vmdk_handle)
    parent_path_spec = image_helper.NewSiblingPathSpec(
        file_system, path_spec, sibling_filename=parent_filename
    )
    parent_location = parent_path_spec.location

    if parent_location in visited_locations:
        raise OSError("Cycle detected in parent image chain.")

    if not file_system.FileEntryExistsByPathSpec(parent_path_spec):
        raise OSError(f"Unable to locate parent image: {parent_filename:s}.")

    parent_vmdk_handle = VMDKOpenHandle(resolver_context, file_system, parent_path_spec)
    parent_vmdk_handles.append(parent_vmdk_handle)
    visited_locations.add(parent_location)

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
            visited_locations=visited_locations,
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
      AccessError: if the access to open a parent image was denied.
      BackEndError: if a parent image cannot be opened.
      MountPointError: if a mount point cannot be resolved.
      OSError: if a parent image could not be opened or does not match.
      PathSpecError: if the path specification is incorrect.
      ValueError: if an argument value is invalid.
    """
    parent_vmdk_handles = []

    if VMDKHasParentImage(vmdk_handle):
        location = getattr(path_spec, "location", None)
        visited_locations = {location} if location else set()
        try:
            _VMDKOpenParentImage(
                resolver_context,
                file_system,
                path_spec,
                vmdk_handle,
                parent_vmdk_handles,
                1,
                visited_locations=visited_locations,
            )

        except (
            errors.AccessError,
            errors.BackEndError,
            errors.MountPointError,
            errors.PathSpecError,
            OSError,
            ValueError,
        ):
            for parent_vmdk_handle in parent_vmdk_handles:
                parent_vmdk_handle.close()

            raise

    return parent_vmdk_handles
