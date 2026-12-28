"""The NTFS path specification resolver helper implementation."""

from dfvfs.file_io import ntfs_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import ntfs_file_system


class NTFSResolverHelper(resolver_helper.ResolverHelper):
    """NTFS resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_NTFS
    _FILE_OBJECT_CLASS = ntfs_file_io.NTFSFile
    _FILE_SYSTEM_CLASS = ntfs_file_system.NTFSFileSystem


manager.ResolverHelperManager.RegisterHelper(NTFSResolverHelper())
