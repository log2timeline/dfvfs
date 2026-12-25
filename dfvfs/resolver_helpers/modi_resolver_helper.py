"""The Mac OS disk image path specification resolver helper implementation."""

from dfvfs.file_io import modi_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class MODIResolverHelper(resolver_helper.ResolverHelper):
    """Mac OS disk image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_MODI
    _FILE_OBJECT_CLASS = modi_file_io.MODIFile


manager.ResolverHelperManager.RegisterHelper(MODIResolverHelper())
