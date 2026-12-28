"""The RAW image path specification resolver helper implementation."""

from dfvfs.file_io import raw_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class RawResolverHelper(resolver_helper.ResolverHelper):
    """RAW storage media image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_RAW
    _FILE_OBJECT_CLASS = raw_file_io.RawFile


manager.ResolverHelperManager.RegisterHelper(RawResolverHelper())
