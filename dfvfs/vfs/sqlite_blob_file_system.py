"""The SQLite blob file system implementation."""

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import sqlite_database
from dfvfs.path import sqlite_blob_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import sqlite_blob_file_entry


class SQLiteBlobFileSystem(file_system.FileSystem):
    """Class that implements a file system object using SQLite blob."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SQLITE_BLOB

    # Maximum BLOB byte size loaded eagerly into memory (256 MiB).
    MAXIMUM_BLOB_SIZE = 256 * 1024 * 1024

    # Maximum number of row_index -> _rowid_ entries cached per table.
    _MAXIMUM_CACHED_ROW_IDENTIFIERS_PER_TABLE = 100000

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._database_object = None
        self._file_object = None
        self._is_utf16_encoding = None
        self._row_identifiers_by_table = {}
        self._table_has_row_identifier = {}

    def _Close(self):
        """Closes a file system.

        Raises:
          OSError: if the close failed.
        """
        if self._database_object:
            self._database_object.Close()
            self._database_object = None

        self._file_object = None
        self._is_utf16_encoding = None
        self._row_identifiers_by_table = {}
        self._table_has_row_identifier = {}

    def _HasRowIdentifier(self, table_name):
        """Determines if a table exposes SQLite's internal _rowid_ column.

        Args:
          table_name (str): name of the table.

        Returns:
          bool: True if the table supports _rowid_ lookups.
        """
        table_key = table_name.lower()
        has_row_identifier = self._table_has_row_identifier.get(table_key)
        if has_row_identifier is None:
            has_row_identifier = False
            if self._database_object and self._database_object.HasTable(table_name):
                quoted_table_name = self._database_object.QuoteIdentifier(table_name)
                has_user_row_identifier_column = False
                try:
                    table_columns = self._database_object.Query(
                        f"PRAGMA table_xinfo({quoted_table_name:s})"
                    )
                    for column_info in table_columns:
                        column_name = column_info[1] if len(column_info) > 1 else None
                        if isinstance(column_name, bytes):
                            column_name = column_name.decode(
                                "utf-8", errors="backslashreplace"
                            )
                        if (
                            isinstance(column_name, str)
                            and column_name.lower() == "_rowid_"
                        ):
                            has_user_row_identifier_column = True
                            break
                except OSError:
                    has_user_row_identifier_column = self._database_object.HasColumn(
                        table_name, "_rowid_"
                    )

                if not has_user_row_identifier_column:
                    try:
                        self._database_object.Query(
                            f"SELECT _rowid_ FROM {quoted_table_name:s} LIMIT 0"
                        )
                        has_row_identifier = True
                    except OSError:
                        has_row_identifier = False
            self._table_has_row_identifier[table_key] = has_row_identifier

        return has_row_identifier

    def _IsUTF16Encoding(self):
        """Determines if the SQLite database uses UTF-16 text encoding.

        Returns:
          bool: True if the database encoding is UTF-16.
        """
        if self._is_utf16_encoding is None:
            self._is_utf16_encoding = False
            if self._database_object:
                try:
                    rows = self._database_object.Query("PRAGMA encoding")
                except OSError:
                    rows = []
                if rows and rows[0]:
                    encoding = rows[0][0]
                    if isinstance(encoding, bytes):
                        encoding = encoding.decode("ascii", errors="backslashreplace")
                    self._is_utf16_encoding = str(encoding).upper().startswith("UTF-16")

        return self._is_utf16_encoding

    def _Open(self, mode="rb"):
        """Opens the file system object defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system object could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

        database_object = sqlite_database.SQLiteDatabaseFile()
        database_object.Open(file_object)

        self._database_object = database_object
        self._file_object = file_object

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.
        """
        row_index = getattr(path_spec, "row_index", None)
        row_condition = getattr(path_spec, "row_condition", None)
        if row_index is None and row_condition is None:
            table_name = getattr(path_spec, "table_name", None)
            column_name = getattr(path_spec, "column_name", None)
            return self.HasColumn(table_name, column_name)

        return self.GetBlobSizeByPathSpec(path_spec, exact_utf16_size=False) is not None

    def GetBlobSizeByPathSpec(
        self, path_spec, exact_utf16_size=True, maximum_size=None
    ):
        """Retrieves the byte length of a blob without reading its contents.

        Args:
          path_spec (PathSpec): path specification.
          exact_utf16_size (Optional[bool]): True to compute the exact UTF-8
              byte length for UTF-16 TEXT values within maximum_size. When
              False, returns the UTF-8 lower bound (UTF-16 byte length // 2)
              without loading the text value into memory.
          maximum_size (Optional[int]): maximum byte size above which UTF-16
              TEXT values are not loaded to measure exact UTF-8 byte length.
              Defaults to MAXIMUM_BLOB_SIZE.

        Returns:
          int: size of the blob in bytes, or None if not available.
        """
        if not self._database_object:
            return None

        table_name = getattr(path_spec, "table_name", None)
        column_name = getattr(path_spec, "column_name", None)
        if not isinstance(table_name, str) or not isinstance(column_name, str):
            return None

        if not self.HasColumn(table_name, column_name):
            return None

        row_condition = getattr(path_spec, "row_condition", None)
        row_index = getattr(path_spec, "row_index", None)
        if row_index is not None and (
            isinstance(row_index, bool)
            or not isinstance(row_index, int)
            or row_index < 0
        ):
            return None

        quoted_column_name = self._database_object.QuoteIdentifier(column_name)
        quoted_table_name = self._database_object.QuoteIdentifier(table_name)

        try:
            if row_condition:
                if (
                    not isinstance(row_condition, tuple)
                    or len(row_condition) != 3
                    or not isinstance(row_condition[0], str)
                    or not self.HasColumn(table_name, row_condition[0])
                    or row_condition[1] not in ("==", "=", "IS")
                ):
                    return None

                quoted_condition_column = self._database_object.QuoteIdentifier(
                    row_condition[0]
                )
                condition_operator = row_condition[1]
                query = (
                    f"SELECT typeof({quoted_column_name:s}), "
                    f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) "
                    f"FROM {quoted_table_name:s} "
                    f"WHERE {quoted_condition_column:s} {condition_operator:s} ? "
                    f"LIMIT 2"
                )
                rows = self._database_object.Query(
                    query, parameters=(row_condition[2],)
                )
            elif (
                row_index is not None
                and not isinstance(row_index, bool)
                and isinstance(row_index, int)
                and row_index >= 0
            ):
                row_identifier = self.GetRowIdentifier(table_name, row_index)
                if row_identifier is not None:
                    query = (
                        f"SELECT typeof({quoted_column_name:s}), "
                        f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) "
                        f"FROM {quoted_table_name:s} "
                        f"WHERE _rowid_ = ?"
                    )
                    rows = self._database_object.Query(
                        query, parameters=(row_identifier,)
                    )
                else:
                    query = (
                        f"SELECT typeof({quoted_column_name:s}), "
                        f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) "
                        f"FROM {quoted_table_name:s} "
                        f"LIMIT 1 OFFSET {row_index:d}"
                    )
                    rows = self._database_object.Query(query)
            else:
                return None
        except OSError:
            return None

        if len(rows) != 1 or len(rows[0]) != 2:
            return None

        value_type, value_size = rows[0]
        if value_type in (b"blob", "blob") and isinstance(value_size, int):
            return value_size

        if value_type in (b"text", "text") and isinstance(value_size, int):
            if self._IsUTF16Encoding():
                if value_size == 0:
                    return 0

                if maximum_size is None:
                    maximum_size = self.MAXIMUM_BLOB_SIZE

                # A UTF-16 string of value_size bytes encodes to at least
                # value_size // 2 UTF-8 bytes. Avoid loading oversized TEXT
                # values into memory solely to compute their exact UTF-8 size.
                minimum_utf8_size = value_size // 2
                if not exact_utf16_size or minimum_utf8_size > maximum_size:
                    return minimum_utf8_size

                try:
                    if row_condition:
                        quoted_condition_column = self._database_object.QuoteIdentifier(
                            row_condition[0]
                        )
                        condition_operator = row_condition[1]
                        text_query = (
                            f"SELECT {quoted_column_name:s} "
                            f"FROM {quoted_table_name:s} "
                            f"WHERE {quoted_condition_column:s} "
                            f"{condition_operator:s} ? LIMIT 2"
                        )
                        text_rows = self._database_object.Query(
                            text_query, parameters=(row_condition[2],)
                        )
                    else:
                        row_identifier = self.GetRowIdentifier(table_name, row_index)
                        if row_identifier is not None:
                            text_query = (
                                f"SELECT {quoted_column_name:s} "
                                f"FROM {quoted_table_name:s} "
                                f"WHERE _rowid_ = ?"
                            )
                            text_rows = self._database_object.Query(
                                text_query, parameters=(row_identifier,)
                            )
                        else:
                            text_query = (
                                f"SELECT {quoted_column_name:s} "
                                f"FROM {quoted_table_name:s} "
                                f"LIMIT 1 OFFSET {row_index:d}"
                            )
                            text_rows = self._database_object.Query(text_query)
                except OSError:
                    return None

                if len(text_rows) != 1 or not isinstance(
                    text_rows[0][0], (bytes, bytearray)
                ):
                    return None
                return len(text_rows[0][0])

            return value_size

        return None

    def GetNumberOfBlobRows(self, table_name, column_name):
        """Retrieves the number of valid blob/text rows in a column.

        Args:
          table_name (str): name of the table.
          column_name (str): name of the column.

        Returns:
          int: number of rows whose column value is of type blob or text.
        """
        if not self._database_object or not self.HasColumn(table_name, column_name):
            return 0

        quoted_column_name = self._database_object.QuoteIdentifier(column_name)
        quoted_table_name = self._database_object.QuoteIdentifier(table_name)
        query = (
            f"SELECT COUNT(*) FROM {quoted_table_name:s} "
            f"WHERE typeof({quoted_column_name:s}) IN ('blob', 'text')"
        )
        try:
            rows = self._database_object.Query(query)
        except OSError:
            return 0

        if not rows or not rows[0] or not isinstance(rows[0][0], int):
            return 0

        return rows[0][0]

    def GetDatabaseFile(self):
        """Retrieves the SQLite database file object.

        Returns:
          SQLiteDatabaseFile: SQLite database file object.
        """
        return self._database_object

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileEntry: a file entry or None.
        """
        row_index = getattr(path_spec, "row_index", None)
        row_condition = getattr(path_spec, "row_condition", None)

        # If no row_index or row_condition is provided, return a directory.
        if row_index is None and row_condition is None:
            table_name = getattr(path_spec, "table_name", None)
            column_name = getattr(path_spec, "column_name", None)
            if not self.HasColumn(table_name, column_name):
                return None

            return sqlite_blob_file_entry.SQLiteBlobFileEntry(
                self._resolver_context, self, path_spec, is_root=True, is_virtual=True
            )

        if self._IsUTF16Encoding():
            raw_size = self.GetBlobSizeByPathSpec(path_spec, exact_utf16_size=False)
            if raw_size is None:
                return None

            blob_size = 0 if raw_size == 0 else None
        else:
            blob_size = self.GetBlobSizeByPathSpec(path_spec)
            if blob_size is None:
                return None

        return sqlite_blob_file_entry.SQLiteBlobFileEntry(
            self._resolver_context, self, path_spec, size=blob_size
        )

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FileEntry: a file entry or None.
        """
        path_spec = sqlite_blob_path_spec.SQLiteBlobPathSpec(
            table_name=self._path_spec.table_name,
            column_name=self._path_spec.column_name,
            parent=self._path_spec.parent,
        )
        return self.GetFileEntryByPathSpec(path_spec)

    def GetRowBlobSizes(self, table_name, column_name):
        """Retrieves (row_index, size) pairs for valid blob/text rows in one pass.

        For UTF-16 databases, non-empty TEXT cells yield None for size so
        directory enumeration does not load raw text contents into memory.

        Args:
          table_name (str): name of the table.
          column_name (str): name of the column.

        Yields:
          tuple[int, Optional[int]]: 0-based row index and byte length (or None
              when resolved lazily) for each valid row.
        """
        if not self._database_object or not self.HasColumn(table_name, column_name):
            return

        quoted_column_name = self._database_object.QuoteIdentifier(column_name)
        quoted_table_name = self._database_object.QuoteIdentifier(table_name)
        is_utf16 = self._IsUTF16Encoding()
        has_row_identifier = self._HasRowIdentifier(table_name)
        if has_row_identifier:
            query = (
                f"SELECT _rowid_, typeof({quoted_column_name:s}), "
                f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) "
                f"FROM {quoted_table_name:s}"
            )
            row_identifier_map = self._row_identifiers_by_table.setdefault(
                table_name.lower(), {}
            )
        else:
            query = (
                f"SELECT typeof({quoted_column_name:s}), "
                f"LENGTH(CAST({quoted_column_name:s} AS BLOB)) "
                f"FROM {quoted_table_name:s}"
            )
            row_identifier_map = None

        try:
            for row_index, row in enumerate(self._database_object.IterQuery(query)):
                if has_row_identifier:
                    if len(row) != 3:
                        continue
                    row_identifier, value_type, value = row
                else:
                    if len(row) != 2:
                        continue
                    row_identifier = None
                    value_type, value = row

                if value_type in (b"blob", "blob") and isinstance(value, int):
                    if (
                        row_identifier_map is not None
                        and row_identifier is not None
                        and len(row_identifier_map)
                        < self._MAXIMUM_CACHED_ROW_IDENTIFIERS_PER_TABLE
                    ):
                        row_identifier_map[row_index] = row_identifier
                    yield row_index, value
                elif value_type in (b"text", "text") and isinstance(value, int):
                    if (
                        row_identifier_map is not None
                        and row_identifier is not None
                        and len(row_identifier_map)
                        < self._MAXIMUM_CACHED_ROW_IDENTIFIERS_PER_TABLE
                    ):
                        row_identifier_map[row_index] = row_identifier
                    if is_utf16:
                        yield row_index, 0 if value == 0 else None
                    else:
                        yield row_index, value
        except OSError:
            return

    def GetRowIdentifier(self, table_name, row_index):
        """Retrieves the cached SQLite _rowid_ for a 0-based row index, if known.

        Args:
          table_name (str): name of the table.
          row_index (int): 0-based row index.

        Returns:
          int: SQLite _rowid_ or None if not cached.
        """
        if not table_name:
            return None
        row_identifiers = self._row_identifiers_by_table.get(table_name.lower())
        if not row_identifiers:
            return None
        return row_identifiers.get(row_index)

    def HasColumn(self, table_name, column_name):
        """Determines if a specific column exists in the specified table.

        Args:
          table_name (str): name of the table.
          column_name (str): name of the column.

        Returns:
          bool: True if the table and column exist.
        """
        if (
            not self._database_object
            or not isinstance(table_name, str)
            or not table_name
            or not isinstance(column_name, str)
            or not column_name
        ):
            return False

        if not self._database_object.HasTable(table_name):
            return False

        return self._database_object.HasColumn(table_name, column_name)

    def IsUTF16Encoding(self):
        """Determines if the SQLite database uses UTF-16 text encoding.

        Returns:
          bool: True if the database encoding is UTF-16.
        """
        return self._IsUTF16Encoding()
