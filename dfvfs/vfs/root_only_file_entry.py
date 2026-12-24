"""The root only file system file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.resolver import resolver
from dfvfs.vfs import file_entry


class RootOnlyFileEntry(file_entry.FileEntry):
    """Root only file system file entry."""

    # pylint: disable=redundant-returns-doc

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          Directory: a directory or None if not available.
        """
        return None

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Returns:
          generator[FileEntry]: sub file entries.
        """
        return iter(())

    @property
    def name(self):
        """str: name of the file entry, without the full path."""
        return ""


class StreamFileEntry(RootOnlyFileEntry):
    """Base class for root-only stream file entries."""

    def __init__(
        self, resolver_context, file_system, path_spec, is_root=False, is_virtual=False
    ):
        """Initializes a file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
          is_virtual (Optional[bool]): True if the file entry is a virtual file
              entry emulated by the corresponding file system.
        """
        super().__init__(
            resolver_context,
            file_system,
            path_spec,
            is_root=is_root,
            is_virtual=is_virtual,
        )
        self._size = None
        self._stream = None
        self.entry_type = definitions.FILE_ENTRY_TYPE_FILE

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        if self._size is None:
            stream = resolver.Resolver.OpenFileObject(
                self.path_spec, resolver_context=self._resolver_context
            )
            if stream:
                self._size = stream.get_size()
                self._stream = stream

        return self._size
