"""The encrypted stream file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.vfs import root_only_file_entry


class EncryptedStreamFileEntry(root_only_file_entry.StreamFileEntry):
    """Encrypted stream file entry."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ENCRYPTED_STREAM
