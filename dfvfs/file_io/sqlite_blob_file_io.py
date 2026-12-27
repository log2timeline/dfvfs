"""The SQLite blob file-like object."""

import os

from dfvfs.file_io import file_io
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class SQLiteBlobFile(file_io.FileIO):
    """File input/output (IO) object using sqlite."""

    # Maximum BLOB byte size loaded eagerly into memory (256 MiB).
    _MAXIMUM_BLOB_SIZE = 256 * 1024 * 1024

    _OPERATORS = frozenset(["==", "=", "IS"])

    def __init__(self, resolver_context, path_spec):
        """Initializes the file-like object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._blob = None
        self._current_offset = 0
        self._database_object = None
        self._file_system = None
        self._number_of_rows = None
        self._size = 0
        self._table_name = None

    def _Close(self):
        """Closes the file-like object."""
        self._blob = None
        self._current_offset = 0
        self._database_object = None
        self._file_system = None
        self._number_of_rows = None
        self._size = 0
        self._table_name = None

    def _Open(self):
        """Opens the file-like object defined by path specification.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        table_name = getattr(self._path_spec, "table_name", None)
        if not isinstance(table_name, str) or not table_name:
            raise errors.PathSpecError("Path specification missing valid table name.")

        column_name = getattr(self._path_spec, "column_name", None)
        if not isinstance(column_name, str) or not column_name:
            raise errors.PathSpecError("Path specification missing valid column name.")

        row_condition = getattr(self._path_spec, "row_condition", None)
        if row_condition:
            if not isinstance(row_condition, tuple) or len(row_condition) != 3:
                raise errors.PathSpecError(
                    "Unsupported row_condition not a tuple in the form: "
                    "(column_name, operator, value)."
                )

        row_index = getattr(self._path_spec, "row_index", None)
        if row_index is not None and (
            isinstance(row_index, bool) or not isinstance(row_index, int)
        ):
            raise errors.PathSpecError("Unsupported row_index not of integer type.")

        if row_index is not None and row_index < 0:
            raise errors.PathSpecError("Unsupported negative row_index.")

        if not row_condition and row_index is None:
            raise errors.PathSpecError(
                "Path specification requires either a row_condition or row_index."
            )

        if self._database_object:
            raise OSError("Database file already set.")

        file_system = resolver.Resolver.OpenFileSystem(
            self._path_spec, resolver_context=self._resolver_context
        )
        database_object = file_system.GetDatabaseFile()
        is_utf16 = file_system.IsUTF16Encoding()

        # Sanity check the table and column names and fetch metadata + blob
        # in a single query (using _rowid_ when cached to avoid O(N) OFFSET).
        rows = []
        error_string = ""
        if not database_object.HasTable(table_name):
            error_string = f"Missing table: {table_name:s}"

        elif not database_object.HasColumn(table_name, column_name):
            error_string = f"Missing column: {column_name:s} in table: {table_name:s}"

        elif row_condition and (
            not isinstance(row_condition[0], str)
            or not database_object.HasColumn(table_name, row_condition[0])
        ):
            condition_column_name = row_condition[0]
            error_string = (
                f"Missing row condition column: {condition_column_name!s} in table: "
                f"{table_name:s}"
            )

        elif row_condition and (
            not isinstance(row_condition[1], str)
            or row_condition[1] not in self._OPERATORS
        ):
            condition_operator = row_condition[1]
            error_string = (
                f"Unsupported row condition operator: {condition_operator!s}."
            )

        else:
            quoted_column_name = database_object.QuoteIdentifier(column_name)
            quoted_table_name = database_object.QuoteIdentifier(table_name)
            if is_utf16:
                case_expression = (
                    f"CASE WHEN (typeof({quoted_column_name:s}) = 'text' AND "
                    f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) <= ?) OR "
                    f"(typeof({quoted_column_name:s}) = 'blob' AND "
                    f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) <= ?) "
                    f"THEN {quoted_column_name:s} ELSE NULL END"
                )
                size_parameters = (self._MAXIMUM_BLOB_SIZE * 2, self._MAXIMUM_BLOB_SIZE)
            else:
                case_expression = (
                    f"CASE WHEN LENGTH(CAST({quoted_column_name:s} AS BLOB)) <= ? "
                    f"THEN {quoted_column_name:s} ELSE NULL END"
                )
                size_parameters = (self._MAXIMUM_BLOB_SIZE,)

            select_clause = (
                f"SELECT typeof({quoted_column_name:s}), "
                f"LENGTH(CAST({quoted_column_name:s} AS BLOB)), "
                f"{case_expression:s} "
                f"FROM {quoted_table_name:s} "
            )
            if not row_condition:
                row_identifier = file_system.GetRowIdentifier(table_name, row_index)
                if row_identifier is not None:
                    query = f"{select_clause:s}WHERE _rowid_ = ?"
                    rows = database_object.Query(
                        query, parameters=size_parameters + (row_identifier,)
                    )
                else:
                    query = f"{select_clause:s}LIMIT 1 OFFSET {row_index:d}"
                    rows = database_object.Query(query, parameters=size_parameters)
            else:
                quoted_condition_column = database_object.QuoteIdentifier(
                    row_condition[0]
                )
                condition_operator = row_condition[1]
                query = (
                    f"{select_clause:s}"
                    f"WHERE {quoted_condition_column:s} {condition_operator:s} ? "
                    f"LIMIT 2"
                )
                rows = database_object.Query(
                    query, parameters=size_parameters + (row_condition[2],)
                )

        # Make sure the query returns a single row, using cursor.rowcount
        # is not reliable for this purpose.
        if not error_string and (len(rows) != 1 or len(rows[0]) != 3):
            if not row_condition:
                error_string = (
                    f"Unable to open blob in table: {table_name:s} and column: "
                    f"{column_name:s} for row: {row_index:d}."
                )

            else:
                row_condition_string = " ".join(
                    [f"{value!s}" for value in iter(row_condition)]
                )
                error_string = (
                    f"Unable to open blob in table: {table_name:s} and column: "
                    f"{column_name:s} where: {row_condition_string:s}."
                )

        if error_string:
            raise OSError(error_string)

        value_type, raw_size, blob = rows[0]
        if isinstance(raw_size, int):
            if value_type in (b"blob", "blob") and raw_size > self._MAXIMUM_BLOB_SIZE:
                raise OSError(
                    f"SQLite blob size exceeds maximum supported size: "
                    f"{self._MAXIMUM_BLOB_SIZE:d}."
                )
            if value_type in (b"text", "text"):
                minimum_utf8_size = raw_size // 2 if is_utf16 else raw_size
                if minimum_utf8_size > self._MAXIMUM_BLOB_SIZE:
                    raise OSError(
                        f"SQLite blob size exceeds maximum supported size: "
                        f"{self._MAXIMUM_BLOB_SIZE:d}."
                    )

        if not isinstance(blob, (bytes, bytearray)):
            raise OSError(
                f"Unsupported non-binary blob value in table: {table_name:s} "
                f"and column: {column_name:s}."
            )

        if len(blob) > self._MAXIMUM_BLOB_SIZE:
            raise OSError(
                f"SQLite blob size exceeds maximum supported size: "
                f"{self._MAXIMUM_BLOB_SIZE:d}."
            )

        self._blob = bytes(blob)
        self._current_offset = 0
        self._database_object = database_object
        self._file_system = file_system
        self._size = len(self._blob)
        self._table_name = table_name

    # TODO: remove this when there is a move this to a central temp file
    # manager. https://github.com/log2timeline/dfvfs/issues/92
    def GetNumberOfRows(self):
        """Retrieves the number of rows of the table.

        Returns:
          int: number of rows.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._database_object:
            raise OSError("Not opened.")

        if self._number_of_rows is None:
            self._number_of_rows = self._database_object.GetNumberOfRows(
                self._table_name
            )

        return self._number_of_rows

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, size=None):
        """Reads a byte string from the file-like object at the current offset.

        The function will read a byte string of the specified size or
        all of the remaining data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None is all
              remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed.
        """
        if not self._database_object:
            raise OSError("Not opened.")

        if self._current_offset < 0:
            raise OSError("Invalid offset value out of bounds.")

        if size == 0 or self._current_offset >= self._size:
            return b""

        if size is None or size < 0:
            size = self._size
        if self._current_offset + size > self._size:
            size = self._size - self._current_offset

        start_offset = self._current_offset
        self._current_offset += size
        return self._blob[start_offset : self._current_offset]

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional(int)): value that indicates whether offset is an absolute
              or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        if not self._database_object:
            raise OSError("Not opened.")

        if whence == os.SEEK_CUR:
            offset += self._current_offset
        elif whence == os.SEEK_END:
            offset += self._size
        elif whence != os.SEEK_SET:
            raise OSError("Unsupported whence.")

        if offset < 0:
            raise OSError("Invalid offset value out of bounds.")

        self._current_offset = offset

    def get_offset(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset into the file-like object.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._database_object:
            raise OSError("Not opened.")

        return self._current_offset

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._database_object:
            raise OSError("Not opened.")

        return self._size
