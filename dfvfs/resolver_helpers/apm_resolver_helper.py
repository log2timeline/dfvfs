"""The APM path specification resolver helper implementation."""

from dfvfs.file_io import apm_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import apm_file_system


class APMResolverHelper(resolver_helper.ResolverHelper):
    """Apple Partition Map (APM) resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_APM
    _FILE_OBJECT_CLASS = apm_file_io.APMFile
    _FILE_SYSTEM_CLASS = apm_file_system.APMFileSystem


manager.ResolverHelperManager.RegisterHelper(APMResolverHelper())
