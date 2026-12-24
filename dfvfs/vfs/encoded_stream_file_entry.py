"""The encoded stream file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.vfs import root_only_file_entry


class EncodedStreamFileEntry(root_only_file_entry.StreamFileEntry):
    """Class that implements an encoded stream file entry."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ENCODED_STREAM
