"""The encrypted stream path specification resolver helper implementation."""

from dfvfs.file_io import encrypted_stream_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper
from dfvfs.vfs import encrypted_stream_file_system


class EncryptedStreamResolverHelper(resolver_helper.ResolverHelper):
    """Encrypted stream resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ENCRYPTED_STREAM
    _FILE_OBJECT_CLASS = encrypted_stream_io.EncryptedStream
    _FILE_SYSTEM_CLASS = encrypted_stream_file_system.EncryptedStreamFileSystem


manager.ResolverHelperManager.RegisterHelper(EncryptedStreamResolverHelper())
