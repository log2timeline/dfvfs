"""The SQLite blob directory implementation."""

from dfvfs.path import sqlite_blob_path_spec
from dfvfs.vfs import directory


class SQLiteBlobDirectory(directory.Directory):
    """SQLite blob directory."""

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          SQLiteBlobPathSpec: a path specification.
        """
        for path_spec, _ in self.GetEntriesWithSizes():
            yield path_spec

    def GetEntriesWithSizes(self):
        """Retrieves directory entries paired with their blob sizes.

        Yields:
          tuple[SQLiteBlobPathSpec, Optional[int]]: path specification and blob
              size (or None when resolved lazily).
        """
        table_name = getattr(self.path_spec, "table_name", None)
        column_name = getattr(self.path_spec, "column_name", None)

        if table_name and column_name:
            for row_index, blob_size in self._file_system.GetRowBlobSizes(
                table_name, column_name
            ):
                yield sqlite_blob_path_spec.SQLiteBlobPathSpec(
                    table_name=table_name,
                    column_name=column_name,
                    row_index=row_index,
                    parent=self.path_spec.parent,
                ), blob_size

    def GetNumberOfEntries(self):
        """Retrieves the number of directory entries without loading rows.

        Returns:
          int: number of valid blob/text directory entries.
        """
        table_name = getattr(self.path_spec, "table_name", None)
        column_name = getattr(self.path_spec, "column_name", None)
        if not table_name or not column_name:
            return 0

        return self._file_system.GetNumberOfBlobRows(table_name, column_name)
