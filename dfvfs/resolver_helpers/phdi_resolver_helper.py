"""The PHDI image path specification resolver helper implementation."""

from dfvfs.file_io import phdi_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class PHDIResolverHelper(resolver_helper.ResolverHelper):
    """PHDI image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_PHDI
    _FILE_OBJECT_CLASS = phdi_file_io.PHDIFile


manager.ResolverHelperManager.RegisterHelper(PHDIResolverHelper())
