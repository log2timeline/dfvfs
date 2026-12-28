"""The compressed stream path specification resolver helper implementation."""

from dfvfs.file_io import compressed_stream_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import compressed_stream_file_system


class CompressedStreamResolverHelper(resolver_helper.ResolverHelper):
    """Compressed stream resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_COMPRESSED_STREAM
    _FILE_OBJECT_CLASS = compressed_stream_io.CompressedStream
    _FILE_SYSTEM_CLASS = compressed_stream_file_system.CompressedStreamFileSystem


manager.ResolverHelperManager.RegisterHelper(CompressedStreamResolverHelper())
