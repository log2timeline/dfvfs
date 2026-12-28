"""The Keramics path specification resolver helper implementation."""

from dfvfs.file_io import keramics_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import keramics_file_system


class KeramicsResolverHelper(resolver_helper.ResolverHelper):
    """Keramics resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_KERAMICS
    _FILE_OBJECT_CLASS = keramics_file_io.KeramicsFile
    _FILE_SYSTEM_CLASS = keramics_file_system.KeramicsFileSystem


manager.ResolverHelperManager.RegisterHelper(KeramicsResolverHelper())
