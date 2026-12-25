"""The operating system path specification resolver helper implementation."""

from dfvfs.file_io import os_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import os_file_system


class OSResolverHelper(resolver_helper.ResolverHelper):
    """Operating system resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OS
    _FILE_OBJECT_CLASS = os_file_io.OSFile
    _FILE_SYSTEM_CLASS = os_file_system.OSFileSystem


manager.ResolverHelperManager.RegisterHelper(OSResolverHelper())
