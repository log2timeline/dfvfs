"""The SQLite blob file path specification resolver helper implementation."""

from dfvfs.file_io import sqlite_blob_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import sqlite_blob_file_system


class SQLiteBlobResolverHelper(resolver_helper.ResolverHelper):
    """SQLite blob resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SQLITE_BLOB
    _FILE_OBJECT_CLASS = sqlite_blob_file_io.SQLiteBlobFile
    _FILE_SYSTEM_CLASS = sqlite_blob_file_system.SQLiteBlobFileSystem


manager.ResolverHelperManager.RegisterHelper(SQLiteBlobResolverHelper())
