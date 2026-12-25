"""The TAR path specification resolver helper implementation."""

from dfvfs.file_io import tar_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import tar_file_system


class TARResolverHelper(resolver_helper.ResolverHelper):
    """TAR resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TAR
    _FILE_OBJECT_CLASS = tar_file_io.TARFile
    _FILE_SYSTEM_CLASS = tar_file_system.TARFileSystem


manager.ResolverHelperManager.RegisterHelper(TARResolverHelper())
