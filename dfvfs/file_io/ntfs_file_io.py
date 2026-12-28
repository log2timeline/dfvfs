"""The NTFS file-like object implementation."""

from dfvfs.file_io import file_object_io
from dfvfs.resolver import resolver


class NTFSFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyfsntfs."""

    _CLOSE_FILE_OBJECT = False

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None
        self._fsntfs_file_entry = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._fsntfs_file_entry = None
        self._file_system = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: pyfsntfs.data_stream or pyfsntfs.file_entry.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        data_stream_name = getattr(path_spec, "data_stream", None)

        self._file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        if not file_entry:
            raise OSError("Unable to open file entry.")

        fsntfs_file_entry = file_entry.GetNTFSFileEntry()
        if not fsntfs_file_entry:
            raise OSError("Unable to open NTFS file entry.")

        self._fsntfs_file_entry = fsntfs_file_entry

        if data_stream_name:
            if not isinstance(data_stream_name, str) or "\x00" in data_stream_name:
                raise OSError(f"Unable to open data stream: {data_stream_name!s}.")
            fsntfs_data_stream = fsntfs_file_entry.get_alternate_data_stream_by_name(
                data_stream_name
            )
            if not fsntfs_data_stream:
                raise OSError(f"Unable to open data stream: {data_stream_name:s}.")
            return fsntfs_data_stream

        if not fsntfs_file_entry.has_default_data_stream():
            raise OSError("Missing default data stream.")

        return fsntfs_file_entry
