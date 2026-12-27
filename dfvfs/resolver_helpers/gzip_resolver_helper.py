"""The gzip file path specification resolver helper implementation."""

from dfvfs.file_io import gzip_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import gzip_file_system


class GzipResolverHelper(resolver_helper.ResolverHelper):
    """Gzip file resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_GZIP
    _FILE_OBJECT_CLASS = gzip_file_io.GzipFile
    _FILE_SYSTEM_CLASS = gzip_file_system.GzipFileSystem


manager.ResolverHelperManager.RegisterHelper(GzipResolverHelper())
