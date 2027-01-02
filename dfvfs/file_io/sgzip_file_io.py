"""The Seekable GZIP (SGZIP) image file-like object."""

from dfvfs.file_io import file_object_io
from dfvfs.lib import errors
from dfvfs.lib import sgzipfile
from dfvfs.resolver import resolver


class SGZIPFile(file_object_io.FileObjectIO):
    """File input/output (IO) object of a SGZIP image."""

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          SGZIPImageFile: SGZIP image file-like object.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            path_spec.parent, resolver_context=self._resolver_context
        )

        sgzip_image_file = sgzipfile.SGZIPImageFile()
        sgzip_image_file.Open(file_object)

        return sgzip_image_file
