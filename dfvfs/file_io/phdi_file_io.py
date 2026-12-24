"""The PHDI image file-like object."""

import pyphdi

from dfvfs.file_io import file_object_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import image_helper
from dfvfs.resolver import resolver


class PHDIFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyphdi."""

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyphdi.handle: a file-like object.

        Raises:
          OSError: if the file-like object could not be opened.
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

        parent_location = getattr(parent_path_spec, "location", None)
        if not parent_location:
            raise errors.PathSpecError(
                "Unsupported parent path specification without location."
            )

        # Note that we cannot use pyphdi's open_extent_data_files_as_file_objects
        # function since it does not handle the file system abstraction dfVFS
        # provides.

        file_system = resolver.Resolver.OpenFileSystem(
            parent_path_spec, resolver_context=self._resolver_context
        )

        file_object = resolver.Resolver.OpenFileObject(
            parent_path_spec, resolver_context=self._resolver_context
        )

        phdi_handle = pyphdi.handle()
        phdi_handle.open_file_object(file_object)

        try:
            number_of_image_descriptors = 0
            extent_data_files = []
            for extent_descriptor in iter(phdi_handle.extent_descriptors):
                for image_descriptor in iter(extent_descriptor.image_descriptors):
                    number_of_image_descriptors += 1

                    filename = image_helper.SanitizeImageFilename(
                        image_descriptor.filename,
                        error_message="Unsupported extent data filename.",
                    )
                    extent_data_file_path_spec = image_helper.NewSiblingPathSpec(
                        file_system, parent_path_spec, sibling_filename=filename
                    )

                    if not file_system.FileEntryExistsByPathSpec(
                        extent_data_file_path_spec
                    ):
                        break

                    extent_data_files.append(extent_data_file_path_spec)

            if len(extent_data_files) != number_of_image_descriptors:
                raise OSError("Unable to locate all extent data files.")

            file_objects = []
            for extent_data_file_path_spec in extent_data_files:
                file_object = resolver.Resolver.OpenFileObject(
                    extent_data_file_path_spec, resolver_context=self._resolver_context
                )
                file_objects.append(file_object)

            phdi_handle.open_extent_data_files_as_file_objects(file_objects)
        except (
            errors.AccessError,
            errors.BackEndError,
            errors.PathSpecError,
            OSError,
            ValueError,
        ):
            phdi_handle.close()
            raise

        return phdi_handle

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
