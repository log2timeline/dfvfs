"""The compressed stream file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.vfs import root_only_file_entry


class CompressedStreamFileEntry(root_only_file_entry.StreamFileEntry):
    """Compressed stream file entry."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_COMPRESSED_STREAM
