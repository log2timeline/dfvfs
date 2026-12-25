"""The CPIO path specification resolver helper implementation."""

from dfvfs.file_io import cpio_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import cpio_file_system


class CPIOResolverHelper(resolver_helper.ResolverHelper):
    """CPIO resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_CPIO
    _FILE_OBJECT_CLASS = cpio_file_io.CPIOFile
    _FILE_SYSTEM_CLASS = cpio_file_system.CPIOFileSystem


# Register the resolver helpers with the resolver.
manager.ResolverHelperManager.RegisterHelper(CPIOResolverHelper())
