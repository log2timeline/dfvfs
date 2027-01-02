"""The Overlay path specification resolver helper implementation."""

from dfvfs.file_io import overlay_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import overlay_file_system


class OverlayResolverHelper(resolver_helper.ResolverHelper):
    """Overlay resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OVERLAY
    _FILE_OBJECT_CLASS = overlay_file_io.OverlayFile
    _FILE_SYSTEM_CLASS = overlay_file_system.OverlayFileSystem


manager.ResolverHelperManager.RegisterHelper(OverlayResolverHelper())
