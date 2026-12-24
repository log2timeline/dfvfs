"""The Virtual Hard Disk image file-like object."""

import pyvhdi

from dfvfs.file_io import file_object_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import image_helper
from dfvfs.resolver import resolver


class VHDIFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyvhdi."""

    # Maximum number of parent images in a chain of differential images.
    _MAXIMUM_PARENT_DEPTH = 32

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._parent_vhdi_files = []
        self._sub_file_objects = []

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()

        for vhdi_file in self._parent_vhdi_files:
            vhdi_file.close()

        self._parent_vhdi_files = []
        self._sub_file_objects = []

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyvhdi.file: a file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          BackEndError: if a parent file object cannot be opened.
          OSError: if the VHDI file or its parent chain cannot be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        parent_path_spec = path_spec.parent
        if parent_path_spec.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            parent_path_spec = resolver.Resolver.ResolveMountPoint(
                parent_path_spec,
                resolver_context=self._resolver_context,
                preserve_os_mount=True,
            )

        file_object = resolver.Resolver.OpenFileObject(
            parent_path_spec, resolver_context=self._resolver_context
        )

        vhdi_file = pyvhdi.file()
        vhdi_file.open_file_object(file_object)

        if vhdi_file.parent_identifier:  # pylint: disable=using-constant-test
            try:
                file_system = resolver.Resolver.OpenFileSystem(
                    parent_path_spec, resolver_context=self._resolver_context
                )
                location = getattr(parent_path_spec, "location", None)
                visited_locations = {location} if location else set()

                self._OpenParentFile(
                    file_system,
                    parent_path_spec,
                    vhdi_file,
                    depth=1,
                    visited_locations=visited_locations,
                )
            except (
                errors.AccessError,
                errors.BackEndError,
                errors.PathSpecError,
                OSError,
                ValueError,
            ):
                for parent_vhdi_file in self._parent_vhdi_files:
                    parent_vhdi_file.close()

                self._parent_vhdi_files = []
                self._sub_file_objects = []
                vhdi_file.close()
                raise

        self._sub_file_objects.append(file_object)

        return vhdi_file

    def _OpenParentFile(
        self, file_system, path_spec, vhdi_file, depth=1, visited_locations=None
    ):
        """Opens the parent file.

        Args:
          file_system (FileSystem): file system of the VHDI file.
          path_spec (PathSpec): path specification of the VHDI file.
          vhdi_file (pyvhdi.file): VHDI file.
          depth (Optional[int]): depth of the parent image in the chain.
          visited_locations (Optional[set[str]]): locations already visited in
              the parent image chain.

        Raises:
          OSError: if the parent image chain exceeds the maximum depth, contains
              a cycle, or has an unsupported parent filename.
          PathSpecError: if the path specification is incorrect.
        """
        if depth > self._MAXIMUM_PARENT_DEPTH:
            raise OSError("Parent image chain exceeds maximum depth.")

        location = getattr(path_spec, "location", None)
        if not location:
            raise errors.PathSpecError(
                "Unsupported path specification without location."
            )

        if visited_locations is None:
            visited_locations = {location}

        parent_filename = image_helper.SanitizeImageFilename(
            vhdi_file.parent_filename,
            error_message="Unsupported parent image filename.",
        )
        parent_file_path_spec = image_helper.NewSiblingPathSpec(
            file_system, path_spec, sibling_filename=parent_filename
        )
        parent_file_location = parent_file_path_spec.location

        if parent_file_location in visited_locations:
            raise OSError("Cycle detected in parent image chain.")

        if not file_system.FileEntryExistsByPathSpec(parent_file_path_spec):
            return

        file_object = resolver.Resolver.OpenFileObject(
            parent_file_path_spec, resolver_context=self._resolver_context
        )

        vhdi_parent_file = pyvhdi.file()
        vhdi_parent_file.open_file_object(file_object)

        self._parent_vhdi_files.append(vhdi_parent_file)
        self._sub_file_objects.append(file_object)
        visited_locations.add(parent_file_location)

        if vhdi_parent_file.parent_identifier:  # pylint: disable=using-constant-test
            self._OpenParentFile(
                file_system,
                parent_file_path_spec,
                vhdi_parent_file,
                depth=depth + 1,
                visited_locations=visited_locations,
            )

        vhdi_file.set_parent(vhdi_parent_file)

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._file_object.get_media_size()
