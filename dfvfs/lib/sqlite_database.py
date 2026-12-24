"""Helper functions for SQLite database support."""

import os
import sqlite3
import tempfile
from urllib import request as urllib_request

from dfvfs.lib import errors


class SQLiteDatabaseFile:
    """SQLite database file using a file-like object."""

    _COPY_BUFFER_SIZE = 2 * 1024 * 1024

    # Maximum database size copied to a temporary file (2 GiB).
    _MAXIMUM_DATABASE_SIZE = 2 * 1024 * 1024 * 1024

    _HAS_TABLE_QUERY = "SELECT name FROM sqlite_master WHERE type = 'table'"

    _HEADER_SIGNATURE = b"SQLite format 3\x00"

    def __init__(self):
        """Initializes the database file object."""
        super().__init__()
        self._column_names_per_table = {}
        self._connection = None
        self._cursor = None
        self._table_names = None
        self._temp_file_path = ""

    def __del__(self):
        """Cleans up the database file object."""
        if getattr(self, "_connection", None) or getattr(self, "_temp_file_path", ""):
            self.Close()

    @classmethod
    def QuoteIdentifier(cls, identifier):
        """Quotes a SQLite identifier safely using double quotes.

        Args:
          identifier (str): SQLite table or column identifier.

        Returns:
          str: double-quoted SQLite identifier.
        """
        escaped_identifier = identifier.replace('"', '""')
        return f'"{escaped_identifier:s}"'

    def Close(self):
        """Closes the database file object.

        Raises:
          OSError: if the close failed.
        """
        if self._connection:
            self._cursor = None
            self._connection.close()
            self._connection = None

        self._column_names_per_table = {}
        self._table_names = None

        if self._temp_file_path:
            # TODO: move this to a central temp file manager and have it track errors.
            # https://github.com/log2timeline/dfvfs/issues/92
            try:
                os.remove(self._temp_file_path)
            except OSError:
                pass

            self._temp_file_path = ""

    def GetNumberOfRows(self, table_name):
        """Retrieves the number of rows in the table.

        Args:
          table_name (str): name of the table.

        Returns:
          int: number of rows.

        Raises:
          OSError: if the file-like object has not been opened or the query fails.
        """
        if not self._connection:
            raise OSError("Not opened.")

        quoted_table_name = self.QuoteIdentifier(table_name)
        query = f"SELECT COUNT(*) FROM {quoted_table_name:s}"
        try:
            self._cursor.execute(query)
        except (sqlite3.Error, ValueError) as exception:
            raise OSError(
                f"Unable to retrieve number of rows of table: {table_name:s} "
                f"with error: {exception!s}"
            )

        row = self._cursor.fetchone()
        if not row:
            raise OSError(f"Unable to retrieve number of rows of table: {table_name:s}")

        number_of_rows = row[0]
        if isinstance(number_of_rows, str):
            try:
                number_of_rows = int(number_of_rows, 10)
            except ValueError as exception:
                raise OSError(
                    (
                        f"Unable to determine number of rows of table: {table_name:s} "
                        f"with error: {exception!s}"
                    )
                )

        return number_of_rows

    def HasColumn(self, table_name, column_name):
        """Determines if a specific column exists.

        Args:
          table_name (str): name of the table.
          column_name (str): name of the column.

        Returns:
          bool: True if the column exists.

        Raises:
          OSError: if the database file is not opened or the query fails.
        """
        if not self._connection:
            raise OSError("Not opened.")

        if not table_name or not column_name:
            return False

        table_name_key = table_name.lower()
        column_names = self._column_names_per_table.get(table_name_key)
        if column_names is None:
            column_names = []

            quoted_table_name = self.QuoteIdentifier(table_name)
            query = f"PRAGMA table_info({quoted_table_name:s})"
            try:
                self._cursor.execute(query)
            except (sqlite3.Error, ValueError) as exception:
                raise OSError(
                    f"Unable to query columns of table: {table_name:s} "
                    f"with error: {exception!s}"
                )

            for row in self._cursor.fetchall():
                if not row[1]:
                    continue

                row_column_name = row[1]
                if isinstance(row_column_name, bytes):
                    row_column_name = row_column_name.decode(
                        "utf-8", errors="backslashreplace"
                    )

                column_names.append(row_column_name.lower())

            self._column_names_per_table[table_name_key] = column_names

        column_name = column_name.lower()
        return column_name in column_names

    def HasTable(self, table_name):
        """Determines if a specific table exists.

        Args:
          table_name (str): name of the table.

        Returns:
          bool: True if the table exists.

        Raises:
          OSError: if the database file is not opened or the query fails.
        """
        if not self._connection:
            raise OSError("Not opened.")

        if not table_name:
            return False

        if self._table_names is None:
            try:
                self._cursor.execute(self._HAS_TABLE_QUERY)
            except (sqlite3.Error, ValueError) as exception:
                raise OSError(f"Unable to query tables with error: {exception!s}")

            table_names = []
            for row in self._cursor.fetchall():
                if not row[0]:
                    continue

                row_table_name = row[0]
                if isinstance(row_table_name, bytes):
                    row_table_name = row_table_name.decode(
                        "utf-8", errors="backslashreplace"
                    )

                table_names.append(row_table_name.lower())

            self._table_names = table_names

        table_name = table_name.lower()
        return table_name in self._table_names

    def IterQuery(self, query, parameters=None):
        """Queries the database file and yields rows incrementally.

        Uses a dedicated cursor so nested queries executed during iteration
        do not disturb the active result set.

        Args:
          query (str): SQL query.
          parameters (Optional[dict|tuple]): query parameters.

        Yields:
          sqlite3.Row: rows resulting from the query.

        Raises:
          OSError: if the database file is not opened or the query fails.
        """
        if not self._connection:
            raise OSError("Not opened.")

        cursor = self._connection.cursor()
        try:
            if parameters:
                cursor.execute(query, parameters)
            else:
                cursor.execute(query)

            yield from cursor
        except (sqlite3.Error, OverflowError, ValueError) as exception:
            raise OSError(f"Unable to query SQLite database with error: {exception!s}")
        finally:
            cursor.close()

    def Open(self, file_object):
        """Opens the database file object.

        Args:
          file_object (FileIO): file-like object.

        Raises:
          OSError: if the SQLite database signature does not match or the
              database cannot be opened.
          ValueError: if the file-like object is invalid.
        """
        if not file_object:
            raise ValueError("Missing file-like object.")

        if self._connection or self._temp_file_path:
            self.Close()

        # Since pysqlite3 cannot interact with a file-like object directly we
        # make a temporary copy. Before making a copy we check the header
        # signature.

        file_object.seek(0, os.SEEK_SET)
        data = file_object.read(len(self._HEADER_SIGNATURE))

        if data != self._HEADER_SIGNATURE:
            raise OSError("Unsupported SQLite database signature.")

        get_size = getattr(file_object, "get_size", None)
        if callable(get_size):
            file_size = get_size()
            if file_size is not None and file_size > self._MAXIMUM_DATABASE_SIZE:
                raise OSError("SQLite database size exceeds maximum supported size.")

        try:
            total_copied_size = 0
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                self._temp_file_path = temp_file.name
                while data:
                    total_copied_size += len(data)
                    if total_copied_size > self._MAXIMUM_DATABASE_SIZE:
                        raise OSError(
                            "SQLite database size exceeds maximum supported size."
                        )
                    temp_file.write(data)
                    data = file_object.read(self._COPY_BUFFER_SIZE)

            database_path = urllib_request.pathname2url(self._temp_file_path)
            database_uri = f"file:{database_path:s}?mode=ro&immutable=1"
            self._connection = sqlite3.connect(database_uri, uri=True)
            self._connection.text_factory = bytes
            self._cursor = self._connection.cursor()
        except (OSError, errors.Error, sqlite3.Error) as exception:
            self.Close()
            raise OSError(f"Unable to open SQLite database with error: {exception!s}")

    def Query(self, query, parameters=None):
        """Queries the database file.

        Args:
          query (str): SQL query.
          parameters (Optional[dict|tuple]): query parameters.

        Returns:
          list[sqlite3.Row]: rows resulting from the query.

        Raises:
          OSError: if the database file is not opened or the query fails.
        """
        if not self._connection:
            raise OSError("Not opened.")

        # Note that we cannot pass parameters as a keyword argument here.
        # A parameters value of None is not supported.
        try:
            if parameters:
                self._cursor.execute(query, parameters)
            else:
                self._cursor.execute(query)

            return self._cursor.fetchall()
        except (sqlite3.Error, OverflowError, ValueError) as exception:
            raise OSError(f"Unable to query SQLite database with error: {exception!s}")
