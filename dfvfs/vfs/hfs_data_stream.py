"""The HFS data stream implementation."""

from dfvfs.vfs import data_stream
from dfvfs.vfs import extent


class HFSDataStream(data_stream.DataStream):
    """File system data stream that uses pyfshfs."""

    def __init__(self, file_entry, fshfs_data_stream):
        """Initializes a HFS data stream.

        Args:
          file_entry (FileEntry): file entry.
          fshfs_data_stream (pyfshfs.data_stream): HFS data stream.
        """
        super().__init__(file_entry)
        self._fshfs_data_stream = fshfs_data_stream

        if fshfs_data_stream:
            self._name = "rsrc"
            self._size = fshfs_data_stream.get_size()

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents of the data stream.
        """
        if not self._fshfs_data_stream:
            return super().GetExtents()

        return extent.GetExtentsFromLibyalObject(self._fshfs_data_stream)
