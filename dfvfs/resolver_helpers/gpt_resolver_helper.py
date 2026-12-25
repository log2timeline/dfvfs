"""The GPT path specification resolver helper implementation."""

from dfvfs.file_io import gpt_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import gpt_file_system


class GPTResolverHelper(resolver_helper.ResolverHelper):
    """GUID Partition Table (GPT) resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_GPT
    _FILE_OBJECT_CLASS = gpt_file_io.GPTFile
    _FILE_SYSTEM_CLASS = gpt_file_system.GPTFileSystem


manager.ResolverHelperManager.RegisterHelper(GPTResolverHelper())
