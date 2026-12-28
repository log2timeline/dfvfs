"""A data slice interface for file-like objects."""

import os


class DataSlice:
    """Data slice interface for file-like objects."""

    def __init__(self, file_object):
        """Initializes the data slice.

        Args:
          file_object (FileIO): a file-like object to read from.
        """
        super().__init__()
        self._file_object = file_object
        self._file_object_size = file_object.get_size()

    # Since this class implements Python interface functions, the following
    # functions are in lower case as an exception to the normal naming
    # convention.

    def __enter__(self):
        """Enters a with statement."""
        return self

    def __exit__(self, unused_type, unused_value, unused_traceback):
        """Exits a with statement."""
        return

    def __getitem__(self, key):
        """Retrieves a range of file data.

        Args:
          key (int|slice): offset or range of offsets to retrieve file data from.

        Returns:
          bytes: range of file data.

        Raises:
          IndexError: if an integer key is out of range.
          TypeError: if the type of the key is not supported.
          ValueError: if the step value of a slice is not None.
        """
        if isinstance(key, int):
            if key < 0:
                key += self._file_object_size
            if key < 0 or key >= self._file_object_size:
                raise IndexError("Data slice index out of range.")

            self._file_object.seek(key, os.SEEK_SET)
            return self._file_object.read(1)

        if not isinstance(key, slice):
            key_type = type(key)
            raise TypeError(f"Unsupported key type: {key_type!s}")

        if key.step is not None:
            raise ValueError(f"Unsupported slice step: {key.step!s}")

        start_offset, end_offset, _ = key.indices(self._file_object_size)
        if end_offset <= start_offset:
            return b""

        self._file_object.seek(start_offset, os.SEEK_SET)
        return self._file_object.read(end_offset - start_offset)

    def __len__(self):
        """Retrieves the file data size.

        Returns:
          int: file data size.
        """
        return self._file_object_size
