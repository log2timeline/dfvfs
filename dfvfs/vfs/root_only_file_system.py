"""The root only file system implementation."""

import abc

from dfvfs.lib import errors
from dfvfs.vfs import file_system


class RootOnlyFileSystem(file_system.FileSystem):
    """Root only file system."""

    # pylint: disable=redundant-returns-doc

    _FILE_ENTRY_CLASS = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        return

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.
        """
        return bool(
            path_spec is not None
            and getattr(path_spec, "type_indicator", None) == self.type_indicator
        )

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileEntry: a file entry or None if not available.
        """
        if not self.FileEntryExistsByPathSpec(path_spec):
            return None

        if self._FILE_ENTRY_CLASS is not None:
            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, is_root=True, is_virtual=True
            )
        return self.GetRootFileEntry()

    @abc.abstractmethod
    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FileEntry: a file entry or None if not available.
        """
