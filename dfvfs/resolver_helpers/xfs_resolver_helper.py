"""The XFS path specification resolver helper implementation."""

from dfvfs.file_io import xfs_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import xfs_file_system


class XFSResolverHelper(resolver_helper.ResolverHelper):
    """XFS resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_XFS
    _FILE_OBJECT_CLASS = xfs_file_io.XFSFile
    _FILE_SYSTEM_CLASS = xfs_file_system.XFSFileSystem


manager.ResolverHelperManager.RegisterHelper(XFSResolverHelper())
