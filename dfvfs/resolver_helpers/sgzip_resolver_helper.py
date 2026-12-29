"""The SGZIP image path specification resolver helper implementation."""

from dfvfs.file_io import sgzip_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class SGZIPResolverHelper(resolver_helper.ResolverHelper):
    """SGZIP image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SGZIP
    _FILE_OBJECT_CLASS = sgzip_file_io.SGZIPFile


manager.ResolverHelperManager.RegisterHelper(SGZIPResolverHelper())
