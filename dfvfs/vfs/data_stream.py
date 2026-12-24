"""The Virtual File System (VFS) data stream interface."""


class DataStream:
    """Data stream interface."""

    def __init__(self, file_entry):
        """Initializes the data stream.

        Args:
          file_entry (FileEntry): file entry.
        """
        super().__init__()
        self._file_entry = file_entry
        self._name = ""
        self._size = 0

    @property
    def name(self):
        """str: name."""
        return self._name

    @property
    def size(self):
        """int: size."""
        if self.IsDefault() and not self._size and self._file_entry is not None:
            file_entry_size = self._file_entry.size
            if file_entry_size is not None:
                return file_entry_size

        return self._size

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents of the data stream.
        """
        if self._file_entry:
            return self._file_entry.GetExtents()
        return []

    def IsDefault(self):
        """Determines if the data stream is the default data stream.

        Returns:
          bool: True if the data stream is the default data stream.
        """
        return not bool(self._name)
