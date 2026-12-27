"""The EXT path specification resolver helper implementation."""

from dfvfs.file_io import ext_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import ext_file_system


class EXTResolverHelper(resolver_helper.ResolverHelper):
    """EXT resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_EXT
    _FILE_OBJECT_CLASS = ext_file_io.EXTFile
    _FILE_SYSTEM_CLASS = ext_file_system.EXTFileSystem


manager.ResolverHelperManager.RegisterHelper(EXTResolverHelper())
