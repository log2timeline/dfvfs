"""The CS path specification resolver helper implementation."""

from dfvfs.file_io import cs_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import cs_file_system


class CSResolverHelper(resolver_helper.ResolverHelper):
    """Logical Volume Manager (CS) resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_CS
    _FILE_OBJECT_CLASS = cs_file_io.CSFile
    _FILE_SYSTEM_CLASS = cs_file_system.CSFileSystem


manager.ResolverHelperManager.RegisterHelper(CSResolverHelper())
