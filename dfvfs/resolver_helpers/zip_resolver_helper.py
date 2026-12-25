"""The ZIP path specification resolver helper implementation."""

from dfvfs.file_io import zip_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import zip_file_system


class ZipResolverHelper(resolver_helper.ResolverHelper):
    """ZIP resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ZIP
    _FILE_OBJECT_CLASS = zip_file_io.ZipFile
    _FILE_SYSTEM_CLASS = zip_file_system.ZipFileSystem


manager.ResolverHelperManager.RegisterHelper(ZipResolverHelper())
