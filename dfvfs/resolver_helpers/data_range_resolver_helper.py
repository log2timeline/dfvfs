"""The data range path specification resolver helper implementation."""

from dfvfs.file_io import data_range_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import data_range_file_system


class DataRangeResolverHelper(resolver_helper.ResolverHelper):
    """Data range resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_DATA_RANGE
    _FILE_OBJECT_CLASS = data_range_io.DataRange
    _FILE_SYSTEM_CLASS = data_range_file_system.DataRangeFileSystem


manager.ResolverHelperManager.RegisterHelper(DataRangeResolverHelper())
