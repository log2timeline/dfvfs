"""The VHD image path specification resolver helper implementation."""

from dfvfs.file_io import vhdi_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class VHDIResolverHelper(resolver_helper.ResolverHelper):
    """VHD image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_VHDI
    _FILE_OBJECT_CLASS = vhdi_file_io.VHDIFile


manager.ResolverHelperManager.RegisterHelper(VHDIResolverHelper())
