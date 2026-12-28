"""The ZIP extracted file-like object implementation."""

import lzma
import os
import struct
import zipfile
import zlib

from dfvfs.file_io import file_io
from dfvfs.resolver import resolver


class ZipFile(file_io.FileIO):
    """File input/output (IO) object using zipfile."""

    # Maximum LZMA dictionary size allowed for ZIP_LZMA entries (256 MiB).
    _MAXIMUM_LZMA_DICTIONARY_SIZE = 256 * 1024 * 1024

    # Maximum uncompressed size allowed for compressed ZIP entries (1 GiB).
    _MAXIMUM_UNCOMPRESSED_SIZE = 1024 * 1024 * 1024

    # Exceptions raised by zipfile when decompressing corrupted data.
    _READ_EXCEPTIONS = (
        EOFError,
        ValueError,
        lzma.LZMAError,
        zipfile.BadZipFile,
        zlib.error,
    )

    # Exceptions raised by zipfile when opening an entry, where RuntimeError
    # is raised for an encrypted entry and NotImplementedError for an
    # unsupported compression method.
    _OPEN_EXCEPTIONS = (
        NotImplementedError,
        RuntimeError,
        ValueError,
        zipfile.BadZipFile,
    )

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._current_offset = 0
        self._file_system = None
        self._uncompressed_stream_size = None
        self._zip_ext_file = None
        self._zip_file = None
        self._zip_info = None

    def _Close(self):
        """Closes the file-like object."""
        if self._zip_ext_file:
            self._zip_ext_file.close()
            self._zip_ext_file = None

        self._zip_file = None
        self._zip_info = None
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

        zip_file = file_system.GetZipFile()
        zip_info = file_entry.GetZipInfo()

        if (
            zip_info.compress_type != zipfile.ZIP_STORED
            and zip_info.file_size > self._MAXIMUM_UNCOMPRESSED_SIZE
        ):
            raise OSError(
                f"Compressed ZIP entry size exceeds maximum: "
                f"{self._MAXIMUM_UNCOMPRESSED_SIZE:d}."
            )

        if zip_info.compress_type == zipfile.ZIP_LZMA and zip_file.fp is not None:
            # pylint: disable=protected-access
            with zip_file._lock:
                zip_file.fp.seek(zip_info.header_offset + 26, os.SEEK_SET)
                local_header_lengths = zip_file.fp.read(4)
                if len(local_header_lengths) == 4:
                    name_length, extra_length = struct.unpack(
                        "<HH", local_header_lengths
                    )
                    zip_file.fp.seek(
                        zip_info.header_offset + 30 + name_length + extra_length,
                        os.SEEK_SET,
                    )
                    lzma_header = zip_file.fp.read(9)
                    if len(lzma_header) == 9:
                        _, properties_size = struct.unpack("<HH", lzma_header[:4])
                        if properties_size != 5:
                            raise OSError("Invalid ZIP LZMA properties size.")
                        dictionary_size = struct.unpack("<I", lzma_header[5:9])[0]
                        if dictionary_size > self._MAXIMUM_LZMA_DICTIONARY_SIZE:
                            raise OSError(
                                f"ZIP LZMA dictionary size exceeds maximum: "
                                f"{self._MAXIMUM_LZMA_DICTIONARY_SIZE:d}."
                            )

        try:
            # The open can fail if the file path in the local file header
            # does not use the same path segment separator as the corresponding
            # entry in the central directory, if the entry is encrypted or if
            # the compression method is not supported.
            zip_ext_file = zip_file.open(zip_info, "r")
        except self._OPEN_EXCEPTIONS as exception:
            raise OSError(f"Unable to open ZIP file with error: {exception!s}")

        self._file_system = file_system
        self._zip_file = zip_file
        self._zip_info = zip_info
        self._zip_ext_file = zip_ext_file

        self._uncompressed_stream_size = self._zip_info.file_size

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

        if size == 0 or self._current_offset >= self._uncompressed_stream_size:
            return b""

        remaining_size = self._uncompressed_stream_size - self._current_offset
        if size is None or size < 0 or size > remaining_size:
            size = remaining_size

        try:
            uncompressed_data = self._zip_ext_file.read(size)
            self._current_offset += len(uncompressed_data)
        except self._READ_EXCEPTIONS as exception:
            raise OSError(f"Unable to read ZIP file with error: {exception!s}")

        return uncompressed_data

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional[int]): value that indicates whether offset is an
              absolute or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if whence == os.SEEK_CUR:
            offset += self._current_offset
        elif whence == os.SEEK_END:
            offset += self._uncompressed_stream_size
        elif whence != os.SEEK_SET:
            raise OSError("Unsupported whence.")

        if offset < 0:
            raise OSError("Invalid offset value less than zero.")

        if offset < self._uncompressed_stream_size:
            try:
                self._zip_ext_file.seek(offset, os.SEEK_SET)
            except self._READ_EXCEPTIONS as exception:
                raise OSError(f"Unable to seek ZIP file with error: {exception!s}")

        # ZipExtFile tell() is not POSIX compliant hence the current offset
        # is tracked separately.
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

        return self._uncompressed_stream_size
