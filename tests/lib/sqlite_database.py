#!/usr/bin/env python3
"""Tests for the SQLite database file helper."""

import io
import os
import sqlite3
import tempfile
import types
import unittest

from dfvfs.lib import errors
from dfvfs.lib import sqlite_database

from tests import test_lib as shared_test_lib


class TestFileObject(io.BytesIO):
    """In-memory file-like object that records the size of every read."""

    def __init__(self, data):
        """Initializes the file-like object.

        Args:
          data (bytes): data.
        """
        super().__init__(data)
        self.read_sizes = []

    def read(self, size=-1):
        """Reads data and records the requested size."""
        self.read_sizes.append(size)
        return super().read(size)

    # pylint: disable=invalid-name
    def get_size(self):
        """Returns the size of the in-memory buffer."""
        return len(self.getvalue())


class SQLiteDatabaseFileTest(shared_test_lib.BaseTestCase):
    """Tests for the SQLite database file."""

    # pylint: disable=protected-access

    def _CreateDatabase(self, number_of_rows):
        """Creates a SQLite database.

        Args:
          number_of_rows (int): number of rows to store.

        Returns:
          bytes: database file content.
        """
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            path = os.path.join(temp_directory, "test.db")
            connection = sqlite3.connect(path)
            connection.execute("CREATE TABLE test (id INTEGER, value TEXT)")
            connection.executemany(
                "INSERT INTO test VALUES (?, ?)",
                ((index, "x" * 100) for index in range(number_of_rows)),
            )
            connection.commit()
            connection.close()

            with open(path, "rb") as file_object:
                return file_object.read()

    def testOpenClose(self):
        """Tests the Open and Close functions."""
        test_file_object = TestFileObject(self._CreateDatabase(10))

        database_file = sqlite_database.SQLiteDatabaseFile()
        database_file.Open(test_file_object)
        try:
            self.assertEqual(database_file.GetNumberOfRows("test"), 10)
            self.assertTrue(os.path.exists(database_file._temp_file_path))
        finally:
            temp_file_path = database_file._temp_file_path
            database_file.Close()

        self.assertFalse(os.path.exists(temp_file_path))

        with self.assertRaises(ValueError):
            database_file.Open(None)

        with self.assertRaises(OSError):
            database_file.Open(TestFileObject(b"Not a SQLite database file"))

    def testOpenCopiesInLargeChunks(self):
        """Tests that Open copies a larger database using large read buffers."""
        # Approximately 6 MiB of database content.
        test_file_object = TestFileObject(self._CreateDatabase(45000))
        self.assertGreater(len(test_file_object.getvalue()), 4 * 1024 * 1024)

        database_file = sqlite_database.SQLiteDatabaseFile()
        database_file.Open(test_file_object)
        try:
            self.assertEqual(database_file.GetNumberOfRows("test"), 45000)

            with open(database_file._temp_file_path, "rb") as file_object:
                self.assertEqual(file_object.read(), test_file_object.getvalue())
        finally:
            database_file.Close()

        # One read for the signature, then reads of the copy buffer size, which
        # must be at least 1 MiB to limit the number of read calls.
        self.assertGreaterEqual(
            sqlite_database.SQLiteDatabaseFile._COPY_BUFFER_SIZE, 1024 * 1024
        )
        self.assertEqual(
            set(test_file_object.read_sizes[1:]),
            {sqlite_database.SQLiteDatabaseFile._COPY_BUFFER_SIZE},
        )
        self.assertLessEqual(len(test_file_object.read_sizes), 6)

    def testErrorAndQueryEdgeCases(self):
        """Tests error handling, HasColumn, HasTable, and Query edge cases."""
        database_file = sqlite_database.SQLiteDatabaseFile()

        # Methods called before Open raise OSError; Close handles missing temp file.
        database_file.Close()
        with self.assertRaises(OSError):
            database_file.GetNumberOfRows("test")
        with self.assertRaises(OSError):
            database_file.HasColumn("test", "id")
        with self.assertRaises(OSError):
            database_file.HasTable("test")

        test_file_object = TestFileObject(self._CreateDatabase(3))
        database_file.Open(test_file_object)
        try:
            self.assertFalse(database_file.HasColumn("test", ""))
            self.assertTrue(database_file.HasColumn("test", "id"))
            self.assertFalse(database_file.HasColumn("test", "missing"))

            self.assertFalse(database_file.HasTable(""))
            self.assertTrue(database_file.HasTable("test"))
            self.assertFalse(database_file.HasTable("missing"))

            rows = database_file.Query("SELECT id FROM test WHERE id = ?", (1,))
            self.assertEqual(rows, [(1,)])

            # IterQuery streams rows incrementally and tolerates interleaved
            # Query calls using a separate cursor.
            iter_rows = []
            for row in database_file.IterQuery(
                "SELECT id FROM test WHERE id >= ? ORDER BY id", (0,)
            ):
                iter_rows.append(row)
                self.assertEqual(
                    database_file.Query("SELECT COUNT(*) FROM test"), [(3,)]
                )
            self.assertEqual(iter_rows, [(0,), (1,), (2,)])

            with self.assertRaises(OSError):
                list(database_file.IterQuery("SELECT * FROM nonexistent_table"))

            # Integer parameters outside SQLite's signed 64-bit range raise
            # OSError instead of unhandled OverflowError.
            with self.assertRaises(OSError):
                database_file.Query("SELECT id FROM test WHERE id = ?", (1 << 63,))
            with self.assertRaises(OSError):
                list(
                    database_file.IterQuery(
                        "SELECT id FROM test WHERE id = ?", (1 << 63,)
                    )
                )

            # Synthetic cursor branches for GetNumberOfRows, HasColumn, HasTable.
            original_cursor = database_file._cursor
            try:
                database_file._cursor = types.SimpleNamespace(
                    execute=lambda _query: None, fetchone=lambda: None
                )
                with self.assertRaises(OSError):
                    database_file.GetNumberOfRows("test")

                database_file._cursor = types.SimpleNamespace(
                    execute=lambda _query: None, fetchone=lambda: ("5",)
                )
                self.assertEqual(database_file.GetNumberOfRows("test"), 5)

                database_file._cursor = types.SimpleNamespace(
                    execute=lambda _query: None, fetchone=lambda: ("not_int",)
                )
                with self.assertRaises(OSError):
                    database_file.GetNumberOfRows("test")

                database_file._column_names_per_table = {}
                database_file._cursor = types.SimpleNamespace(
                    execute=lambda _query: None,
                    fetchall=lambda: [(0, ""), (1, b"col_a")],
                )
                self.assertTrue(database_file.HasColumn("t2", "col_a"))

                database_file._table_names = None
                database_file._cursor = types.SimpleNamespace(
                    execute=lambda _query: None,
                    fetchall=lambda: [("",), (b"tbl_a",)],
                )
                self.assertTrue(database_file.HasTable("tbl_a"))
            finally:
                database_file._cursor = original_cursor
        finally:
            database_file.Close()

        # Closed Query and IterQuery raise OSError.
        with self.assertRaises(OSError):
            database_file.Query("SELECT 1")
        with self.assertRaises(OSError):
            list(database_file.IterQuery("SELECT 1"))

    def testQuotedIdentifiersTempCleanupAndReadOnly(self):
        """Tests identifier quoting, temp cleanup on error, and schema cache reset."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            path = os.path.join(temp_directory, "special.db")
            connection = sqlite3.connect(path)
            connection.execute(
                'CREATE TABLE "order ""table""" ("my col" BLOB, id INTEGER)'
            )
            connection.execute(
                'INSERT INTO "order ""table""" VALUES (?, ?)', (b"abc", 1)
            )
            connection.commit()
            connection.close()

            with open(path, "rb") as file_object:
                db_bytes = file_object.read()

        database_file = sqlite_database.SQLiteDatabaseFile()
        database_file.Open(TestFileObject(db_bytes))
        try:
            self.assertTrue(database_file.HasTable('order "table"'))
            self.assertTrue(database_file.HasColumn('order "table"', "my col"))
            self.assertEqual(database_file.GetNumberOfRows('order "table"'), 1)
            # Read-only mode prevents mutations.
            with self.assertRaises(OSError):
                database_file.Query('DELETE FROM "order ""table"""')
        finally:
            database_file.Close()

        # Re-opening on a different database clears cached table/column metadata.
        database_file.Open(TestFileObject(self._CreateDatabase(2)))
        try:
            self.assertFalse(database_file.HasTable('order "table"'))
            self.assertTrue(database_file.HasTable("test"))
        finally:
            database_file.Close()

        # Failing mid-read during Open removes the temporary file.
        class _FailingMidReadFile:
            """File object that fails after returning a valid SQLite header."""

            # pylint: disable=invalid-name

            def __init__(self):
                self._calls = 0

            def seek(self, _offset, _whence=0):
                """Seeks."""
                return

            def read(self, _size=-1):
                """Returns SQLite header first, then raises OSError."""
                self._calls += 1
                if self._calls == 1:
                    return b"SQLite format 3\x00"
                raise OSError("disk read failed")

        failing_db = sqlite_database.SQLiteDatabaseFile()
        with self.assertRaises(OSError):
            failing_db.Open(_FailingMidReadFile())
        self.assertEqual(failing_db._temp_file_path, "")

        # BackEndError mid-copy also removes the temporary file immediately.
        class _BackEndErrorMidReadFile(_FailingMidReadFile):
            """File object that raises BackEndError after header."""

            def read(self, _size=-1):
                """Returns SQLite header first, then raises BackEndError."""
                self._calls += 1
                if self._calls == 1:
                    return b"SQLite format 3\x00"
                raise errors.BackEndError("backend read failed")

        backend_fail_db = sqlite_database.SQLiteDatabaseFile()
        with self.assertRaises(OSError):
            backend_fail_db.Open(_BackEndErrorMidReadFile())
        self.assertEqual(backend_fail_db._temp_file_path, "")

        # Database exceeding _MAXIMUM_DATABASE_SIZE raises OSError and cleans up
        # immediately via get_size() without streaming gigabytes to temp disk.
        capped_db = sqlite_database.SQLiteDatabaseFile()
        setattr(capped_db, "_MAXIMUM_DATABASE_SIZE", 1024)
        oversized_file = TestFileObject(db_bytes)
        with self.assertRaises(OSError):
            capped_db.Open(oversized_file)
        self.assertEqual(capped_db._temp_file_path, "")
        self.assertEqual(len(oversized_file.read_sizes), 1)


if __name__ == "__main__":
    unittest.main()
