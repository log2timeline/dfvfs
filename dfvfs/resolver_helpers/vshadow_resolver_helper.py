"""The VSS path specification resolver helper implementation."""

from dfvfs.file_io import vshadow_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import vshadow_file_system


class VShadowResolverHelper(resolver_helper.ResolverHelper):
    """Volume Shadow Snapshots (VSS) resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_VSHADOW
    _FILE_OBJECT_CLASS = vshadow_file_io.VShadowFile
    _FILE_SYSTEM_CLASS = vshadow_file_system.VShadowFileSystem


manager.ResolverHelperManager.RegisterHelper(VShadowResolverHelper())
