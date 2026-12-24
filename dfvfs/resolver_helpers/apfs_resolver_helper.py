"""The APFS path specification resolver helper implementation."""

from dfvfs.file_io import apfs_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import apfs_file_system


class APFSResolverHelper(resolver_helper.ResolverHelper):
    """APFS resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_APFS
    _FILE_OBJECT_CLASS = apfs_file_io.APFSFile
    _FILE_SYSTEM_CLASS = apfs_file_system.APFSFileSystem


manager.ResolverHelperManager.RegisterHelper(APFSResolverHelper())
