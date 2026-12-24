"""The HFS path specification resolver helper implementation."""

from dfvfs.file_io import hfs_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import hfs_file_system


class HFSResolverHelper(resolver_helper.ResolverHelper):
    """HFS resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_HFS
    _FILE_OBJECT_CLASS = hfs_file_io.HFSFile
    _FILE_SYSTEM_CLASS = hfs_file_system.HFSFileSystem


manager.ResolverHelperManager.RegisterHelper(HFSResolverHelper())
