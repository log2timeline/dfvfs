#!/usr/bin/env python3
"""Tests for the file system implementation using sqlite blob."""

import os
import sqlite3
import tempfile
import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import sqlite_blob_file_system

from tests import test_lib as shared_test_lib


class SQLiteBlobFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests for the sqlite blob file system."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["blob.db"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._sqlite_blob_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            table_name="myblobs",
            column_name="blobs",
            row_condition=("name", "==", "mmssms.db"),
            parent=test_os_path_spec,
        )

        self._sqlite_blob_path_spec_2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            table_name="myblobs",
            column_name="blobs",
            row_index=2,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
            self._resolver_context, self._sqlite_blob_path_spec_2
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        result = file_system.FileEntryExistsByPathSpec(self._sqlite_blob_path_spec)
        self.assertTrue(result)

        result = file_system.FileEntryExistsByPathSpec(self._sqlite_blob_path_spec_2)
        self.assertTrue(result)

        root_entry = file_system.GetRootFileEntry()
        self.assertTrue(file_system.FileEntryExistsByPathSpec(root_entry.path_spec))

        missing_row_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            table_name="myblobs",
            column_name="blobs",
            row_index=999,
            parent=self._sqlite_blob_path_spec.parent,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(missing_row_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(missing_row_spec))

        missing_table_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            table_name="nonexistent",
            column_name="blobs",
            parent=self._sqlite_blob_path_spec.parent,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(missing_table_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(missing_table_spec))

        # Invalid row_index paired with row_condition is rejected.
        bad_mixed_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            table_name="myblobs",
            column_name="blobs",
            row_condition=("name", "==", "mmssms.db"),
            row_index=-1,
            parent=self._sqlite_blob_path_spec.parent,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_mixed_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_mixed_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(self._sqlite_blob_path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "WHERE name == 'mmssms.db'")

        file_entry = file_system.GetFileEntryByPathSpec(self._sqlite_blob_path_spec_2)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "OFFSET 2")

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "myblobs.blobs")

    def testUTF16EncodingAndFiltering(self):
        """Tests UTF-16 TEXT byte lengths and NULL/non-blob row filtering."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            db_path = os.path.join(temp_directory, "utf16.db")
            connection = sqlite3.connect(db_path)
            try:
                connection.execute("PRAGMA encoding = 'UTF-16le'")
                connection.execute("CREATE TABLE items (data BLOB)")
                connection.execute("INSERT INTO items (data) VALUES (?)", ("hello",))
                connection.execute("INSERT INTO items (data) VALUES (?)", (b"abcdef",))
                connection.execute("INSERT INTO items (data) VALUES (?)", (None,))
                connection.execute("INSERT INTO items (data) VALUES (?)", (42,))
                connection.execute(
                    "INSERT INTO items (data) VALUES (?)", ("h\u00e9llo",)
                )
                connection.execute(
                    "INSERT INTO items (data) VALUES (?)", ("abcde\u00e9\u00e9",)
                )
                connection.execute(
                    "CREATE TABLE user_row_identifier (_rowid_ TEXT, data BLOB)"
                )
                connection.execute(
                    "INSERT INTO user_row_identifier (_rowid_, data) VALUES (?, ?)",
                    ("dup", b"row0"),
                )
                connection.execute(
                    "INSERT INTO user_row_identifier (_rowid_, data) VALUES (?, ?)",
                    ("dup", b"row1"),
                )
                connection.execute(
                    "CREATE TABLE gen_row_identifier ("
                    "id INTEGER, "
                    "_rowid_ INTEGER GENERATED ALWAYS AS (1) VIRTUAL, "
                    "data BLOB)"
                )
                connection.execute(
                    "INSERT INTO gen_row_identifier (id, data) VALUES (?, ?)",
                    (1, b"gen0"),
                )
                connection.execute(
                    "INSERT INTO gen_row_identifier (id, data) VALUES (?, ?)",
                    (2, b"gen1"),
                )
                connection.commit()
            finally:
                connection.close()

            os_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=db_path
            )
            root_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="items",
                column_name="data",
                parent=os_spec,
            )
            file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
                self._resolver_context, root_spec
            )
            file_system.Open()

            # UTF-16 TEXT rows report exact UTF-8 byte lengths matching GetFileObject.
            for row_index, expected_bytes in (
                (0, b"hello"),
                (1, b"abcdef"),
                (4, "h\u00e9llo".encode("utf-8")),
            ):
                row_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_SQLITE_BLOB,
                    table_name="items",
                    column_name="data",
                    row_index=row_index,
                    parent=os_spec,
                )
                entry = file_system.GetFileEntryByPathSpec(row_spec)
                self.assertIsNotNone(entry)
                self.assertEqual(entry.size, len(expected_bytes))
                file_object = entry.GetFileObject()
                self.assertEqual(file_object.get_size(), len(expected_bytes))
                self.assertEqual(file_object.read(), expected_bytes)

            # NULL and integer rows are excluded.
            for invalid_index in (2, 3):
                bad_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_SQLITE_BLOB,
                    table_name="items",
                    column_name="data",
                    row_index=invalid_index,
                    parent=os_spec,
                )
                self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
                self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))

            # Single-pass sub_file_entries yields only valid rows using a single
            # streaming metadata query without fetching raw text cells.
            database_object = file_system.GetDatabaseFile()
            query_calls = []
            original_iter_query = database_object.IterQuery
            original_query = database_object.Query

            def _CountingIterQuery(query, parameters=None):
                """Counts SQL queries executed during directory operations."""
                query_calls.append(query)
                yield from original_iter_query(query, parameters=parameters)

            setattr(database_object, "IterQuery", _CountingIterQuery)
            try:
                root_entry = file_system.GetRootFileEntry()
                sub_entries = list(root_entry.sub_file_entries)
            finally:
                setattr(database_object, "IterQuery", original_iter_query)

            self.assertEqual(len(query_calls), 1)
            self.assertIn("LENGTH(CAST(", query_calls[0])
            self.assertNotIn("CASE WHEN", query_calls[0])
            self.assertEqual(
                [(entry.name, entry.size) for entry in sub_entries],
                [("OFFSET 0", 5), ("OFFSET 1", 6), ("OFFSET 4", 6), ("OFFSET 5", 9)],
            )

            # number_of_sub_file_entries uses a single SELECT COUNT(*) query.
            count_queries = []

            def _CountingCountQuery(query, parameters=None):
                """Records SQL queries executed during number_of_sub_file_entries."""
                count_queries.append(query)
                return original_query(query, parameters=parameters)

            setattr(database_object, "Query", _CountingCountQuery)
            try:
                self.assertEqual(root_entry.number_of_sub_file_entries, 4)
            finally:
                setattr(database_object, "Query", original_query)

            self.assertEqual(len(count_queries), 1)
            self.assertIn("SELECT COUNT(*)", count_queries[0])

            # Oversized UTF-16 TEXT values return the UTF-8 lower bound without
            # running a raw SELECT <column> query, while values whose UTF-16
            # byte size exceeds maximum_size but whose UTF-8 lower bound fits
            # still report exact UTF-8 byte length.
            oversized_queries = []

            def _OversizedQuery(query, parameters=None):
                """Records SQL queries executed for capped GetBlobSizeByPathSpec."""
                oversized_queries.append(query)
                return original_query(query, parameters=parameters)

            row0_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="items",
                column_name="data",
                row_index=0,
                parent=os_spec,
            )
            row5_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="items",
                column_name="data",
                row_index=5,
                parent=os_spec,
            )
            setattr(database_object, "Query", _OversizedQuery)
            try:
                # "hello" in UTF-16 is 10 bytes (lower bound 5 > maximum_size 3).
                capped_size = file_system.GetBlobSizeByPathSpec(
                    row0_spec, maximum_size=3
                )
            finally:
                setattr(database_object, "Query", original_query)

            self.assertEqual(capped_size, 5)
            self.assertEqual(len(oversized_queries), 1)

            # "abcdeéé" is 14 UTF-16 bytes (lower bound 7 <= 10), exact UTF-8 size 9.
            self.assertEqual(
                file_system.GetBlobSizeByPathSpec(row5_spec, maximum_size=10), 9
            )

            # Table with user-defined _rowid_ column disables row identifier cache
            # and still lists and resolves every row accurately.
            user_row_identifier_root_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="user_row_identifier",
                column_name="data",
                parent=os_spec,
            )
            user_row_identifier_fs = sqlite_blob_file_system.SQLiteBlobFileSystem(
                self._resolver_context, user_row_identifier_root_spec
            )
            user_row_identifier_fs.Open()
            self.assertFalse(
                user_row_identifier_fs._HasRowIdentifier("user_row_identifier")
            )
            user_row_identifier_entries = list(
                user_row_identifier_fs.GetRootFileEntry().sub_file_entries
            )
            self.assertEqual(
                [(entry.name, entry.size) for entry in user_row_identifier_entries],
                [("OFFSET 0", 4), ("OFFSET 1", 4)],
            )
            self.assertEqual(
                user_row_identifier_entries[1].GetFileObject().read(),
                b"row1",
            )
            self.assertFalse(
                user_row_identifier_fs.GetDatabaseFile().HasColumn(None, "data")
            )

            # Non-string table_name or column_name returns False/None safely.
            bad_table_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name=123,
                column_name="data",
                parent=os_spec,
            )
            self.assertFalse(
                user_row_identifier_fs.FileEntryExistsByPathSpec(bad_table_spec)
            )
            self.assertIsNone(
                user_row_identifier_fs.GetFileEntryByPathSpec(bad_table_spec)
            )
            self.assertFalse(user_row_identifier_fs.HasColumn(123, "data"))
            self.assertFalse(
                user_row_identifier_fs.HasColumn("user_row_identifier", 123)
            )

            # Table with a generated _rowid_ column also disables _rowid_ cache.
            gen_row_identifier_root_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="gen_row_identifier",
                column_name="data",
                parent=os_spec,
            )
            gen_row_identifier_fs = sqlite_blob_file_system.SQLiteBlobFileSystem(
                self._resolver_context, gen_row_identifier_root_spec
            )
            gen_row_identifier_fs.Open()
            self.assertFalse(
                gen_row_identifier_fs._HasRowIdentifier("gen_row_identifier")
            )
            gen_entries = list(
                gen_row_identifier_fs.GetRootFileEntry().sub_file_entries
            )
            self.assertEqual(len(gen_entries), 2)
            self.assertEqual(gen_entries[1].GetFileObject().read(), b"gen1")

            # Per-table row identifier cache respects
            # _MAXIMUM_CACHED_ROW_IDENTIFIERS_PER_TABLE.
            capped_cache_fs = sqlite_blob_file_system.SQLiteBlobFileSystem(
                self._resolver_context, root_spec
            )
            setattr(capped_cache_fs, "_MAXIMUM_CACHED_ROW_IDENTIFIERS_PER_TABLE", 2)
            capped_cache_fs.Open()
            list(capped_cache_fs.GetRootFileEntry().sub_file_entries)
            self.assertLessEqual(
                len(capped_cache_fs._row_identifiers_by_table.get("items", {})), 2
            )

            # When both row_condition and row_index are set, name matches
            # row_condition (same priority as size and GetFileObject).
            mixed_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                table_name="items",
                column_name="data",
                row_condition=("data", "==", "hello"),
                row_index=1,
                parent=os_spec,
            )
            mixed_entry = file_system.GetFileEntryByPathSpec(mixed_spec)
            self.assertIsNotNone(mixed_entry)
            self.assertEqual(mixed_entry.name, "WHERE data == 'hello'")
            self.assertEqual(mixed_entry.size, 5)


if __name__ == "__main__":
    unittest.main()
