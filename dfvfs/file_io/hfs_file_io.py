"""The Hierarchical File System (HFS) file-like object implementation."""

from dfvfs.file_io import file_object_io
from dfvfs.resolver import resolver


class HFSFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyfshfs.file_entry."""

    _CLOSE_FILE_OBJECT = False

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None
        self._fshfs_file_entry = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._fshfs_file_entry = None
        self._file_system = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: pyfshfs.data_stream or pyfshfs.file_entry.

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

        if not data_stream_name and not file_entry.IsFile():
            raise OSError("Not a regular file.")

        fshfs_file_entry = file_entry.GetHFSFileEntry()
        if not fshfs_file_entry:
            raise OSError("Unable to open HFS file entry.")

        self._fshfs_file_entry = fshfs_file_entry

        if data_stream_name == "rsrc":
            fshfs_data_stream = fshfs_file_entry.get_resource_fork()
            if not fshfs_data_stream:
                raise OSError("Unable to open data stream: rsrc.")
            return fshfs_data_stream

        if data_stream_name:
            raise OSError(f"Unable to open data stream: {data_stream_name:s}.")

        return fshfs_file_entry
