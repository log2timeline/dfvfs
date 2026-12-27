"""The TSK partition path specification resolver helper implementation."""

from dfvfs.file_io import tsk_partition_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import tsk_partition_file_system


class TSKPartitionResolverHelper(resolver_helper.ResolverHelper):
    """SleuthKit (TSK) partition presolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TSK_PARTITION
    _FILE_OBJECT_CLASS = tsk_partition_file_io.TSKPartitionFile
    _FILE_SYSTEM_CLASS = tsk_partition_file_system.TSKPartitionFileSystem


manager.ResolverHelperManager.RegisterHelper(TSKPartitionResolverHelper())
