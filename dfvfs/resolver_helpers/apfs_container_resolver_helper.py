"""The APFS container path specification resolver helper implementation."""

from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import apfs_container_file_system


class APFSContainerResolverHelper(resolver_helper.ResolverHelper):
    """APFS container resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_APFS_CONTAINER
    _FILE_SYSTEM_CLASS = apfs_container_file_system.APFSContainerFileSystem


manager.ResolverHelperManager.RegisterHelper(APFSContainerResolverHelper())
