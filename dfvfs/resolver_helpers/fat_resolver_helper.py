"""The FAT path specification resolver helper implementation."""

from dfvfs.file_io import fat_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import fat_file_system


class FATResolverHelper(resolver_helper.ResolverHelper):
    """FAT resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_FAT
    _FILE_OBJECT_CLASS = fat_file_io.FATFile
    _FILE_SYSTEM_CLASS = fat_file_system.FATFileSystem


manager.ResolverHelperManager.RegisterHelper(FATResolverHelper())
