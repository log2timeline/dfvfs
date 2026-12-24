"""The encoded stream path specification resolver helper implementation."""

from dfvfs.file_io import encoded_stream_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import encoded_stream_file_system


class EncodedStreamResolverHelper(resolver_helper.ResolverHelper):
    """Encoded stream resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ENCODED_STREAM
    _FILE_OBJECT_CLASS = encoded_stream_io.EncodedStream
    _FILE_SYSTEM_CLASS = encoded_stream_file_system.EncodedStreamFileSystem


manager.ResolverHelperManager.RegisterHelper(EncodedStreamResolverHelper())
