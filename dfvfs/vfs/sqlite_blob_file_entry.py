"""The SQLite blob file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.path import sqlite_blob_path_spec
from dfvfs.vfs import file_entry
from dfvfs.vfs import sqlite_blob_directory


class SQLiteBlobFileEntry(file_entry.FileEntry):
    """SQLite blob file entry."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SQLITE_BLOB

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        is_root=False,
        is_virtual=False,
        size=None,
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
          size (Optional[int]): size of the blob in bytes, if already known.
        """
        super().__init__(
            resolver_context,
            file_system,
            path_spec,
            is_root=is_root,
            is_virtual=is_virtual,
        )
        self._size = size

        if is_virtual:
            self.entry_type = definitions.FILE_ENTRY_TYPE_DIRECTORY
        else:
            self.entry_type = definitions.FILE_ENTRY_TYPE_FILE

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          SQLiteBlobDirectory: a directory.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return sqlite_blob_directory.SQLiteBlobDirectory(
            self._file_system, self.path_spec
        )

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          SQLiteBlobFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            for path_spec, blob_size in self._directory.GetEntriesWithSizes():
                yield SQLiteBlobFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec,
                    size=blob_size,
                )

    @property
    def name(self):
        """str: name of the file entry, which does not include the full path."""
        row_condition = getattr(self.path_spec, "row_condition", None)
        if row_condition is not None and len(row_condition) == 3:
            column_name, operator, value = row_condition
            if isinstance(value, str):
                value = f"'{value:s}'"
            return f"WHERE {column_name:s} {operator:s} {value!s}"

        row_index = getattr(self.path_spec, "row_index", None)
        if row_index is not None:
            return f"OFFSET {row_index:d}"

        # Directory name is full name of column: <table>.<column>
        table_name = getattr(self.path_spec, "table_name", None)
        column_name = getattr(self.path_spec, "column_name", None)
        if table_name and column_name:
            return f"{table_name:s}.{column_name:s}"

        return ""

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        if self._size is None and not self._is_virtual:
            self._size = self._file_system.GetBlobSizeByPathSpec(self.path_spec)

        return self._size

    def GetParentFileEntry(self):
        """Retrieves the parent file entry.

        Returns:
          SQLiteBlobFileEntry: parent file entry or None if not available.
        """
        # If the file entry is a sub entry, return the SQLite blob directory.
        if self._is_virtual:
            return None

        path_spec = sqlite_blob_path_spec.SQLiteBlobPathSpec(
            table_name=self.path_spec.table_name,
            column_name=self.path_spec.column_name,
            parent=self.path_spec.parent,
        )
        return SQLiteBlobFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec,
            is_root=True,
            is_virtual=True,
        )
