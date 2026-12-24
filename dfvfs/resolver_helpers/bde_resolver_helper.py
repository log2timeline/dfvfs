"""The BDE volume path specification resolver helper implementation."""

from dfvfs.file_io import bde_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import bde_file_system


class BDEResolverHelper(resolver_helper.ResolverHelper):
    """BDE volume resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BDE
    _FILE_OBJECT_CLASS = bde_file_io.BDEFile
    _FILE_SYSTEM_CLASS = bde_file_system.BDEFileSystem


manager.ResolverHelperManager.RegisterHelper(BDEResolverHelper())
