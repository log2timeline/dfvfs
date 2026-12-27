"""The VMDK image path specification resolver helper implementation."""

from dfvfs.file_io import vmdk_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class VMDKResolverHelper(resolver_helper.ResolverHelper):
    """VMDK image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_VMDK
    _FILE_OBJECT_CLASS = vmdk_file_io.VMDKFile


manager.ResolverHelperManager.RegisterHelper(VMDKResolverHelper())
