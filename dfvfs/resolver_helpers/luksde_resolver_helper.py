"""The LUKSDE volume path specification resolver helper implementation."""

from dfvfs.file_io import luksde_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import luksde_file_system


class LUKSDEResolverHelper(resolver_helper.ResolverHelper):
    """LUKSDE volume resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_LUKSDE
    _FILE_OBJECT_CLASS = luksde_file_io.LUKSDEFile
    _FILE_SYSTEM_CLASS = luksde_file_system.LUKSDEFileSystem


manager.ResolverHelperManager.RegisterHelper(LUKSDEResolverHelper())
