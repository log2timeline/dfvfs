#!/usr/bin/env python3
"""Tests for the SQLite blob file-like object."""

import os
import sqlite3
import tempfile
import unittest

from dfvfs.file_io import sqlite_blob_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import sqlite_blob_file_system

from tests.file_io import test_lib


class SQLiteBlobFileWithConditionTest(test_lib.SyslogTestCase):
    """The unit test for a SQLite blob file-like object using row condition."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.db"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._sqlite_blob_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            column_name="blob",
            parent=test_os_path_spec,
            row_condition=("identifier", "==", "myblob"),
            table_name="blobs",
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)


class SQLiteBlobFileWithIndexTest(test_lib.SyslogTestCase):
    """The unit test for a SQLite blob file-like object using row index."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.db"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._sqlite_blob_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            column_name="blob",
            parent=test_os_path_spec,
            row_index=0,
            table_name="blobs",
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetNumberOfRowsAndErrors(self):
        """Tests GetNumberOfRows and error handling."""
        file_object = sqlite_blob_file_io.SQLiteBlobFile(
            self._resolver_context, self._sqlite_blob_path_spec
        )
        with self.assertRaises(OSError):
            file_object.GetNumberOfRows()
        with self.assertRaises(OSError):
            file_object.read(1)
        with self.assertRaises(OSError):
            file_object.seek(0)
        with self.assertRaises(OSError):
            file_object.get_offset()
        with self.assertRaises(OSError):
            file_object.get_size()

        file_object.Open()
        try:
            self.assertEqual(file_object.GetNumberOfRows(), 1)
            # Call again to exercise cached _number_of_rows.
            self.assertEqual(file_object.GetNumberOfRows(), 1)
            self.assertEqual(file_object.read(0), b"")

            file_object._current_offset = -1
            with self.assertRaises(OSError):
                file_object.read(1)
            file_object._current_offset = 0

            with self.assertRaises(OSError):
                file_object._Open()
        finally:
            file_object.close()

        parent = self._sqlite_blob_path_spec.parent

        # Missing parent.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            column_name="blob",
            parent=parent,
            row_index=0,
            table_name="blobs",
        )
        test_path_spec.parent = None
        with self.assertRaises(errors.PathSpecError):
            sqlite_blob_file_io.SQLiteBlobFile(
                self._resolver_context, test_path_spec
            ).Open()

        # Missing table_name, column_name, invalid row_condition/row_index, or neither.
        for attribute, value in (
            ("table_name", None),
            ("column_name", None),
            ("row_condition", ("only_two", "=")),
            ("row_index", "not_an_int"),
            ("row_index", -1),
            ("row_index", True),
        ):
            test_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="blob",
                parent=parent,
                row_index=0,
                table_name="blobs",
            )
            setattr(test_path_spec, attribute, value)
            with self.assertRaises(errors.PathSpecError):
                sqlite_blob_file_io.SQLiteBlobFile(
                    self._resolver_context, test_path_spec
                ).Open()

        neither_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SQLITE_BLOB,
            column_name="blob",
            parent=parent,
            row_index=0,
            table_name="blobs",
        )
        neither_path_spec.row_index = None
        with self.assertRaises(errors.PathSpecError):
            sqlite_blob_file_io.SQLiteBlobFile(
                self._resolver_context, neither_path_spec
            ).Open()

        # Database query validation errors.
        for kwargs in (
            {"table_name": "missing_table", "column_name": "blob", "row_index": 0},
            {"table_name": "blobs", "column_name": "missing_col", "row_index": 0},
            {
                "table_name": "blobs",
                "column_name": "blob",
                "row_condition": ("missing_col", "==", "myblob"),
            },
            {
                "table_name": "blobs",
                "column_name": "blob",
                "row_condition": ("identifier", "!=", "myblob"),
            },
            {"table_name": "blobs", "column_name": "blob", "row_index": 999},
            {
                "table_name": "blobs",
                "column_name": "blob",
                "row_condition": ("identifier", "==", "nonexistent"),
            },
        ):
            test_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                parent=parent,
                **kwargs,
            )
            with self.assertRaises(OSError):
                sqlite_blob_file_io.SQLiteBlobFile(
                    self._resolver_context, test_path_spec
                ).Open()

    def testNullCellsSpecialIdentifiersEmptyTableAndSharedDatabase(self):
        """Tests NULL/non-bytes cells, quoted identifiers, empty tables, and sharing."""
        resolver_context = context.Context()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            db_path = os.path.join(temp_directory, "edge.db")
            connection = sqlite3.connect(db_path)
            connection.execute(
                'CREATE TABLE "order items" ("row key" TEXT, "raw data" BLOB)'
            )
            connection.execute(
                'INSERT INTO "order items" VALUES (?, ?)', ("ok", b"hello world")
            )
            connection.execute(
                'INSERT INTO "order items" VALUES (?, ?)', ("null_row", None)
            )
            connection.execute(
                'INSERT INTO "order items" VALUES (?, ?)', ("int_row", 12345)
            )
            connection.execute("CREATE TABLE empty_table (blob BLOB)")
            connection.commit()
            connection.close()

            os_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=db_path
            )

            # Quoted identifiers and negative read(-1).
            ok_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="raw data",
                parent=os_path_spec,
                row_condition=("row key", "==", "ok"),
                table_name="order items",
            )
            blob_file = sqlite_blob_file_io.SQLiteBlobFile(
                resolver_context, ok_path_spec
            )
            blob_file.Open()
            self.assertEqual(blob_file.read(5), b"hello")
            self.assertEqual(blob_file.read(-1), b" world")
            shared_db = blob_file._database_object

            # Opening a second row reuses the same SQLiteDatabaseFile instance
            # while the file system stays cached in resolver_context.
            idx_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="raw data",
                parent=os_path_spec,
                row_index=0,
                table_name="order items",
            )
            blob_file_2 = sqlite_blob_file_io.SQLiteBlobFile(
                resolver_context, idx_path_spec
            )
            blob_file_2.Open()
            self.assertIs(blob_file_2._database_object, shared_db)

            blob_file._Close()
            blob_file._is_open = False
            with self.assertRaises(OSError):
                blob_file.read(1)

            # NULL and integer cells raise OSError instead of TypeError.
            for row_index in (1, 2):
                bad_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_SQLITE_BLOB,
                    column_name="raw data",
                    parent=os_path_spec,
                    row_index=row_index,
                    table_name="order items",
                )
                with self.assertRaises(OSError):
                    sqlite_blob_file_io.SQLiteBlobFile(
                        resolver_context, bad_spec
                    ).Open()

            # Blob exceeding _MAXIMUM_BLOB_SIZE raises OSError.
            capped_blob = sqlite_blob_file_io.SQLiteBlobFile(
                resolver_context, idx_path_spec
            )
            setattr(capped_blob, "_MAXIMUM_BLOB_SIZE", 2)
            with self.assertRaises(OSError):
                capped_blob.Open()

            # Empty table directory yields 0 entries without crashing.
            empty_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="blob",
                parent=os_path_spec,
                table_name="empty_table",
            )
            file_system = sqlite_blob_file_system.SQLiteBlobFileSystem(
                resolver_context, empty_spec
            )
            file_system.Open()
            root_entry = file_system.GetRootFileEntry()
            self.assertEqual(list(root_entry.sub_file_entries), [])

            # UTF-16 TEXT cells enforce _MAXIMUM_BLOB_SIZE without loading
            # oversized cells and without double-loading valid cells.
            utf16_db_path = os.path.join(temp_directory, "utf16_cap.db")
            utf16_connection = sqlite3.connect(utf16_db_path)
            try:
                utf16_connection.execute("PRAGMA encoding = 'UTF-16le'")
                utf16_connection.execute("CREATE TABLE texts (body TEXT)")
                utf16_connection.execute(
                    "INSERT INTO texts (body) VALUES (?)", ("abcdefghij",)
                )
                utf16_connection.execute(
                    "INSERT INTO texts (body) VALUES (?)", ("\u4e00\u4e01",)
                )
                utf16_connection.execute(
                    "INSERT INTO texts (body) VALUES (?)", ("abcde\u00e9\u00e9",)
                )
                utf16_connection.execute(
                    "CREATE TABLE user_row_identifier (_rowid_ TEXT, body BLOB)"
                )
                utf16_connection.execute(
                    "INSERT INTO user_row_identifier (_rowid_, body) VALUES (?, ?)",
                    ("dup", b"first"),
                )
                utf16_connection.execute(
                    "INSERT INTO user_row_identifier (_rowid_, body) VALUES (?, ?)",
                    ("dup", b"second"),
                )
                utf16_connection.commit()
            finally:
                utf16_connection.close()

            utf16_os_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=utf16_db_path
            )
            ascii_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="body",
                parent=utf16_os_spec,
                row_index=0,
                table_name="texts",
            )
            cjk_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="body",
                parent=utf16_os_spec,
                row_index=1,
                table_name="texts",
            )
            mixed_utf16_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="body",
                parent=utf16_os_spec,
                row_index=2,
                table_name="texts",
            )

            utf16_fs = sqlite_blob_file_system.SQLiteBlobFileSystem(
                resolver_context, ascii_spec
            )
            utf16_fs.Open()
            resolver_context.CacheFileSystem(ascii_spec, utf16_fs)
            utf16_db = utf16_fs.GetDatabaseFile()
            executed_queries = []
            original_utf16_query = utf16_db.Query

            def _RecordingQuery(query, parameters=None):
                """Records SQL queries executed while opening UTF-16 blobs."""
                executed_queries.append(query)
                return original_utf16_query(query, parameters=parameters)

            setattr(utf16_db, "Query", _RecordingQuery)
            try:
                # 10 ASCII chars -> 20 UTF-16 bytes -> lower bound 10 > cap 4.
                # Rejected before running SELECT "body".
                over_ascii = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, ascii_spec
                )
                setattr(over_ascii, "_MAXIMUM_BLOB_SIZE", 4)
                with self.assertRaises(OSError):
                    over_ascii.Open()
                self.assertFalse(
                    any('SELECT "body" FROM' in query for query in executed_queries)
                )

                # Exact-cap UTF-16 ASCII (10 UTF-8 bytes, 20 UTF-16 bytes) and
                # mixed UTF-16 (9 UTF-8 bytes, 14 UTF-16 bytes) succeed at cap 10.
                exact_ascii = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, ascii_spec
                )
                setattr(exact_ascii, "_MAXIMUM_BLOB_SIZE", 10)
                exact_ascii.Open()
                try:
                    self.assertEqual(exact_ascii.read(), b"abcdefghij")
                finally:
                    exact_ascii.close()

                mixed_utf16 = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, mixed_utf16_spec
                )
                setattr(mixed_utf16, "_MAXIMUM_BLOB_SIZE", 10)
                mixed_utf16.Open()
                try:
                    self.assertEqual(
                        mixed_utf16.read(), "abcde\u00e9\u00e9".encode("utf-8")
                    )
                finally:
                    mixed_utf16.close()

                # Valid open fetches the blob in a single query.
                executed_queries.clear()
                valid_ascii = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, ascii_spec
                )
                valid_ascii.Open()
                try:
                    self.assertEqual(valid_ascii.read(), b"abcdefghij")
                finally:
                    valid_ascii.close()
                self.assertEqual(len(executed_queries), 1)

                # Enumerating sub_file_entries populates _rowid_ cache so opening
                # by row_index uses WHERE _rowid_ = ? instead of OFFSET.
                list(utf16_fs.GetRootFileEntry().sub_file_entries)
                executed_queries.clear()
                valid_row_identifier = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, ascii_spec
                )
                valid_row_identifier.Open()
                try:
                    self.assertEqual(valid_row_identifier.read(), b"abcdefghij")
                finally:
                    valid_row_identifier.close()
                self.assertEqual(len(executed_queries), 1)
                self.assertIn("WHERE _rowid_ = ?", executed_queries[0])

                # 2 CJK chars -> 4 UTF-16 bytes (lower bound 2 <= cap 4),
                # but 6 UTF-8 bytes > cap 4 -> rejected after decode check.
                over_cjk = sqlite_blob_file_io.SQLiteBlobFile(
                    resolver_context, cjk_spec
                )
                setattr(over_cjk, "_MAXIMUM_BLOB_SIZE", 4)
                with self.assertRaises(OSError):
                    over_cjk.Open()
            finally:
                setattr(utf16_db, "Query", original_utf16_query)

            # Table with a user-defined _rowid_ column containing duplicates
            # falls back to OFFSET instead of misusing WHERE _rowid_ = ?.
            user_row_identifier_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_SQLITE_BLOB,
                column_name="body",
                parent=utf16_os_spec,
                row_index=1,
                table_name="user_row_identifier",
            )
            user_row_identifier_blob = sqlite_blob_file_io.SQLiteBlobFile(
                resolver_context, user_row_identifier_spec
            )
            user_row_identifier_blob.Open()
            try:
                self.assertEqual(user_row_identifier_blob.read(), b"second")
            finally:
                user_row_identifier_blob.close()

            resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
