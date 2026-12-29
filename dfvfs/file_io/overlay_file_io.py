"""The Overlay file-like object implementation."""

import os

from dfvfs.file_io import file_object_io
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class OverlayFile(file_object_io.FileObjectIO):
    """File input/output (IO) object for an Overlay file system."""

    _CLOSE_FILE_OBJECT = False

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (OverlayPathSpec): path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._file_system = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (OverlayPathSpec): path specification.

        Returns:
          FileIO: underlying backing layer file-like object.

        Raises:
          NotSupported: when path specification has a data stream.
          OSError: if the file entry does not exist, is not a regular file, or
              cannot be opened.
        """
        data_stream = getattr(path_spec, "data_stream", None)
        if data_stream:
            raise errors.NotSupported(
                f"Open data stream: {data_stream:s} not supported."
            )

        self._file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        if not file_entry:
            raise OSError("Unable to open file entry.")

        if not file_entry.IsFile():
            raise OSError("Not a regular file.")

        base_file_entry = file_entry.GetBaseFileEntry()
        file_object = base_file_entry.GetFileObject()
        if not file_object:
            raise OSError("Unable to open overlay backing file object.")

        file_object.seek(0, os.SEEK_SET)
        return file_object
