"""The TAR extracted file-like object implementation."""

# Note: that tarfile.ExFileObject is not POSIX compliant for seeking
# beyond the file size, hence it is wrapped in an instance of file_io.FileIO.

import os
import tarfile

from dfvfs.file_io import file_io
from dfvfs.resolver import resolver


class TARFile(file_io.FileIO):
    """File input/output (IO) object using tarfile."""

    # Maximum expanded size for sparse TAR members to bound memory usage on
    # crafted archives (1 GiB).
    _MAXIMUM_SPARSE_SIZE = 1024 * 1024 * 1024

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._current_offset = 0
        self._file_system = None
        self._size = 0
        self._tar_ext_file = None

    def _Close(self):
        """Closes the file-like object."""
        self._tar_ext_file.close()
        self._tar_ext_file = None

        self._file_system = None

    def _Open(self):
        """Opens the file-like object defined by path specification.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        file_system = resolver.Resolver.OpenFileSystem(
            self._path_spec, resolver_context=self._resolver_context
        )
        file_entry = file_system.GetFileEntryByPathSpec(self._path_spec)
        if not file_entry:
            raise OSError("Unable to retrieve file entry.")

        if not file_entry.IsFile():
            raise OSError("Not a regular file.")

        self._file_system = file_system
        tar_file = self._file_system.GetTARFile()
        tar_info = file_entry.GetTARInfo()

        if tar_info.size < 0:
            raise OSError(f"Invalid TAR member size: {tar_info.size:d}.")

        if (
            getattr(tar_info, "sparse", None) is not None
            and tar_info.size > self._MAXIMUM_SPARSE_SIZE
        ):
            raise OSError(
                f"Sparse TAR member size: {tar_info.size:d} exceeds maximum "
                f"supported size: {self._MAXIMUM_SPARSE_SIZE:d}."
            )

        self._tar_ext_file = tar_file.extractfile(tar_info)

        self._current_offset = 0
        self._size = tar_info.size

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, size=None):
        """Reads a byte string from the file-like object at the current offset.

        The function will read a byte string of the specified size or
        all of the remaining data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None is all
              remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if self._current_offset < 0:
            raise OSError("Invalid current offset value less than zero.")

        if self._current_offset >= self._size or size == 0:
            return b""

        if size is None or size < 0 or self._current_offset + size > self._size:
            size = self._size - self._current_offset

        try:
            if self._tar_ext_file.tell() != self._current_offset:
                self._tar_ext_file.seek(self._current_offset, os.SEEK_SET)
            data = self._tar_ext_file.read(size)
        except (EOFError, tarfile.ReadError) as exception:
            raise OSError(f"Unable to read TAR file with error: {exception!s}")

        # It is possible the that returned data size is not the same as the
        # requested data size. At this layer we don't care and this discrepancy
        # should be dealt with on a higher layer if necessary.
        self._current_offset += len(data)

        return data

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional(int)): value that indicates whether offset is an absolute
              or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if whence == os.SEEK_CUR:
            offset += self._current_offset
        elif whence == os.SEEK_END:
            offset += self._size
        elif whence != os.SEEK_SET:
            raise OSError("Unsupported whence.")

        if offset < 0:
            raise OSError("Invalid offset value less than zero.")

        self._current_offset = offset

    def get_offset(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset into the file-like object.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._current_offset

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._size
