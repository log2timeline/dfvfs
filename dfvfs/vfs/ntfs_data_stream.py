"""The NTFS data stream implementation."""

from dfvfs.vfs import data_stream
from dfvfs.vfs import extent


class NTFSDataStream(data_stream.DataStream):
    """File system data stream that uses pyfsntfs."""

    def __init__(self, file_entry, fsntfs_data_stream):
        """Initializes a NTFS data stream.

        Args:
          file_entry (FileEntry): file entry.
          fsntfs_data_stream (pyfsntfs.data_stream): NTFS data stream.
        """
        super().__init__(file_entry)
        self._fsntfs_data_stream = fsntfs_data_stream

        if fsntfs_data_stream:
            self._name = fsntfs_data_stream.name
            self._size = fsntfs_data_stream.get_size()

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents of the data stream.
        """
        if not self._fsntfs_data_stream:
            return super().GetExtents()

        return extent.GetExtentsFromLibyalObject(self._fsntfs_data_stream)
