"""The LVM path specification resolver helper implementation."""

from dfvfs.file_io import lvm_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import lvm_file_system


class LVMResolverHelper(resolver_helper.ResolverHelper):
    """Logical Volume Manager (LVM) resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_LVM
    _FILE_OBJECT_CLASS = lvm_file_io.LVMFile
    _FILE_SYSTEM_CLASS = lvm_file_system.LVMFileSystem


manager.ResolverHelperManager.RegisterHelper(LVMResolverHelper())
