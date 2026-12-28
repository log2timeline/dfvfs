"""Gzip compressed stream file."""

# Note: do not rename file to gzip.py this can cause the exception:
# AttributeError: 'module' object has no attribute 'GzipFile'
# when using pip.

import bisect
import os

from dtfabric.runtime import fabric as dtfabric_fabric

from dfvfs.compression import zlib_decompressor
from dfvfs.lib import data_format
from dfvfs.lib import errors


class _GzipDecompressorState:
    """Deflate decompressor wrapper for reading a gzip member.

    This class encapsulates the state of a deflate decompression object, as well
    as the location of the decompressor's source data.

    Attributes:
      uncompressed_offset (int): offset into the uncompressed data in a gzip
          member last emitted by the state object.
    """

    _MAXIMUM_READ_SIZE = 64 * 1024
    _MAXIMUM_UNCOMPRESSED_READ_SIZE = 2 * 1024 * 1024

    def __init__(self, stream_start):
        """Initializes a gzip member decompressor wrapper.

        Args:
          stream_start (int): offset to the compressed stream within the containing
              file object.
        """
        super().__init__()
        self._compressed_data = b""
        self._decompressor = None
        self._last_read = stream_start
        self.uncompressed_offset = 0

    @property
    def eof(self):
        """bool: True if the end of the deflate stream has been reached."""
        if self._decompressor is None:
            return False

        return self._decompressor.eof

    @property
    def last_read(self):
        """int: file offset reached in the parent file-like object."""
        return self._last_read

    def GetUnusedData(self):
        """Retrieves any bytes past the end of the compressed data.

        Unused data can be any bytes after a Deflate compressed block (or chunk).

        Returns:
          bytes: data past the end of the compressed data, if any has been read from
              the gzip file.
        """
        if self._decompressor is None:
            return b""

        return self._decompressor.unused_data

    def HasBufferedData(self):
        """Determines if the decompressor has buffered data ready to decompress.

        Returns:
          bool: True if more uncompressed data can be read without reading the
              underlying file-like object.
        """
        if self._decompressor is None:
            return False

        return not self._decompressor.eof and not self._decompressor.needs_input

    def Read(self, file_object):
        """Reads the next uncompressed data from the gzip stream.

        Args:
          file_object (FileIO): file object that contains the compressed stream.

        Returns:
          bytes: next uncompressed data from the compressed stream.
        """
        if self._decompressor is None:
            self._decompressor = zlib_decompressor.DeflateDecompressor()

        if self._decompressor.eof:
            return b""

        if self.HasBufferedData():
            decompressed_data, remaining_compressed_data = (
                self._decompressor.Decompress(
                    self._compressed_data,
                    max_length=self._MAXIMUM_UNCOMPRESSED_READ_SIZE,
                )
            )
            self._compressed_data = remaining_compressed_data
            self.uncompressed_offset += len(decompressed_data)
            return decompressed_data

        file_object.seek(self._last_read, os.SEEK_SET)
        read_data = file_object.read(self._MAXIMUM_READ_SIZE)
        self._last_read = file_object.get_offset()

        if not read_data and not self._compressed_data:
            return b""

        compressed_data = b"".join([self._compressed_data, read_data])
        decompressed_data, remaining_compressed_data = self._decompressor.Decompress(
            compressed_data, max_length=self._MAXIMUM_UNCOMPRESSED_READ_SIZE
        )

        self._compressed_data = remaining_compressed_data
        self.uncompressed_offset += len(decompressed_data)
        return decompressed_data


class GzipMember(data_format.DataFormat):
    """Gzip member.

    Gzip files have no index of members, so each member must be read
    sequentially before metadata and random seeks are possible. This class
    provides caching of gzip member data during the initial read of each member.

    Attributes:
      comment (str): comment stored in the member.
      member_end_offset (int): offset to the end of the member in the parent file
          object.
      member_start_offset (int): offset to the start of the member in the parent
          file object.
      operating_system (int): type of file system on which the compression
          took place.
      original_filename (str): original filename of the uncompressed file.
      uncompressed_data_offset (int): offset of the start of the uncompressed
          data in this member relative to the whole gzip file's uncompressed data.
      uncompressed_data_size (int): total size of the data in this gzip member
          after decompression.
    """

    _DATA_TYPE_FABRIC_DEFINITION_FILE = os.path.join(
        os.path.dirname(__file__), "gzipfile.yaml"
    )

    with open(_DATA_TYPE_FABRIC_DEFINITION_FILE, "rb") as file_object:
        _DATA_TYPE_FABRIC_DEFINITION = file_object.read()

    _DATA_TYPE_FABRIC = dtfabric_fabric.DataTypeFabric(
        yaml_definition=_DATA_TYPE_FABRIC_DEFINITION
    )

    _MEMBER_HEADER = _DATA_TYPE_FABRIC.CreateDataTypeMap("gzip_member_header")

    _MEMBER_FOOTER = _DATA_TYPE_FABRIC.CreateDataTypeMap("gzip_member_footer")

    _UINT16LE = _DATA_TYPE_FABRIC.CreateDataTypeMap("uint16le")

    _CSTRING_READ_SIZE = 4096
    _MAXIMUM_CSTRING_SIZE = 65536

    _GZIP_SIGNATURE = 0x8B1F

    _COMPRESSION_METHOD_DEFLATE = 8

    _FLAG_FTEXT = 0x01
    _FLAG_FHCRC = 0x02
    _FLAG_FEXTRA = 0x04
    _FLAG_FNAME = 0x08
    _FLAG_FCOMMENT = 0x10

    _FLAGS_RESERVED = 0xE0

    # The maximum size of the uncompressed data cache.
    _UNCOMPRESSED_DATA_CACHE_SIZE = 2 * 1024 * 1024

    def __init__(
        self,
        file_object,
        member_start_offset,
        uncompressed_data_offset,
        cache_budget=None,
        maximum_uncompressed_size=None,
    ):
        """Initializes a gzip member.

        Args:
          file_object (FileIO): file-like object, containing the gzip member.
          member_start_offset (int): offset to the beginning of the gzip member
              in the containing file.
          uncompressed_data_offset (int): offset of the start of the uncompressed
              data in this member relative to the whole gzip file's uncompressed
              data.
          cache_budget (Optional[int]): maximum number of uncompressed bytes
              allowed to be cached during initialization, where None defaults
              to _UNCOMPRESSED_DATA_CACHE_SIZE.
          maximum_uncompressed_size (Optional[int]): maximum uncompressed bytes
              allowed for this member, where None disables the limit.

        Raises:
          FileFormatError: if the uncompressed member size exceeds
              maximum_uncompressed_size.
        """
        super().__init__()
        self._cache = b""
        # End offset of the cached uncompressed data of the member.
        self._cache_end_offset = None
        # Start offset of the cached uncompressed data of the member.
        self._cache_start_offset = None

        self.comment = None
        self.modification_time = None
        self.operating_system = None
        self.original_filename = None

        if cache_budget is None:
            cache_budget = self._UNCOMPRESSED_DATA_CACHE_SIZE

        file_size = file_object.get_size()

        file_object.seek(member_start_offset, os.SEEK_SET)
        self._ReadMemberHeader(file_object)

        cached_parts = []
        can_cache_all = cache_budget > 0
        uncompressed_data_size = 0

        compressed_data_offset = file_object.get_offset()
        decompressor_state = _GzipDecompressorState(compressed_data_offset)

        # Read the member data to determine the uncompressed data size and
        # the offset of the member footer.
        file_offset = compressed_data_offset
        while not decompressor_state.eof and (
            file_offset < file_size or decompressor_state.HasBufferedData()
        ):
            previous_offset = decompressor_state.last_read
            had_buffered_data = decompressor_state.HasBufferedData()
            decompressed_data = decompressor_state.Read(file_object)
            uncompressed_data_size += len(decompressed_data)
            if (
                maximum_uncompressed_size is not None
                and uncompressed_data_size > maximum_uncompressed_size
            ):
                raise errors.FileFormatError(
                    (
                        f"Gzip uncompressed size exceeds maximum: "
                        f"{maximum_uncompressed_size:d}."
                    )
                )

            if can_cache_all:
                if uncompressed_data_size < cache_budget:
                    if decompressed_data:
                        cached_parts.append(decompressed_data)
                else:
                    can_cache_all = False
                    cached_parts = []

            if decompressor_state.eof:
                unused_data = decompressor_state.GetUnusedData()
                file_offset = decompressor_state.last_read - len(unused_data)
                file_object.seek(file_offset, os.SEEK_SET)
                break

            file_offset = decompressor_state.last_read
            if (
                not decompressed_data
                and not decompressor_state.HasBufferedData()
                and not had_buffered_data
                and file_offset == previous_offset
            ):
                break

        # Do not read the last member footer if it is missing or truncated,
        # which is a common corruption scenario.
        if file_size - file_offset >= self._MEMBER_FOOTER.GetSizeHint():
            self._ReadStructureFromFileObject(
                file_object, file_offset, self._MEMBER_FOOTER
            )
            member_end_offset = file_object.get_offset()
        else:
            member_end_offset = file_size

        # Initialize the member with data.
        self._file_object = file_object
        self._file_object.seek(member_start_offset, os.SEEK_SET)

        # Cache uncompressed data of gzip files that fit entirely in the cache.
        if can_cache_all and uncompressed_data_size > 0:
            self._cache = b"".join(cached_parts)
            self._cache_start_offset = 0
            self._cache_end_offset = uncompressed_data_size

        # Offset to the beginning of the compressed data in the file object.
        self._compressed_data_start = compressed_data_offset
        self._decompressor_state = _GzipDecompressorState(compressed_data_offset)

        # Offset to the start of the member in the parent file object.
        self.member_start_offset = member_start_offset

        # Offset to the end of the member in the parent file object.
        self.member_end_offset = member_end_offset

        # Total size of the data in this gzip member after decompression.
        self.uncompressed_data_size = uncompressed_data_size

        # Offset of the start of the uncompressed data in this member relative to
        # the whole gzip file's uncompressed data.
        self.uncompressed_data_offset = uncompressed_data_offset

    def _GetCacheSize(self):
        """Determines the size of the uncompressed cached data.

        Returns:
          int: number of cached bytes.
        """
        if None in (self._cache_start_offset, self._cache_end_offset):
            return 0

        return self._cache_end_offset - self._cache_start_offset

    def _IsCacheFull(self):
        """Checks whether the uncompressed data cache is full.

        Returns:
          bool: True if the cache is full.
        """
        return self._GetCacheSize() >= self._UNCOMPRESSED_DATA_CACHE_SIZE

    def _LoadDataIntoCache(self, file_object, minimum_offset):
        """Reads and decompresses the data in the member.

        This function already loads as much data as possible in the cache, up to
        UNCOMPRESSED_DATA_CACHE_SIZE bytes.

        Args:
          file_object (FileIO): file-like object.
          minimum_offset (int): offset into this member's uncompressed data at
              which the cache should start.
        """
        # Decompression can only be performed from beginning to end of the stream.
        # So, if data before the current position of the decompressor in the stream
        # is required, it is necessary to throw away the current decompression
        # state and start again.
        if minimum_offset < self._decompressor_state.uncompressed_offset:
            self._ResetDecompressorState()

        cache_parts = [self._cache] if self._cache else []
        cache_is_full = self._IsCacheFull()
        while not cache_is_full:
            previous_offset = self._decompressor_state.last_read
            had_buffered_data = self._decompressor_state.HasBufferedData()
            decompressed_data = self._decompressor_state.Read(file_object)
            # Note that decompressed_data will be empty if there is no data left
            # to read and decompress.
            if not decompressed_data:
                if self._decompressor_state.eof:
                    self._ResetDecompressorState()
                    break
                if (
                    not self._decompressor_state.HasBufferedData()
                    and not had_buffered_data
                    and self._decompressor_state.last_read == previous_offset
                ):
                    break
                continue

            decompressed_data_length = len(decompressed_data)
            decompressed_end_offset = self._decompressor_state.uncompressed_offset
            decompressed_start_offset = (
                decompressed_end_offset - decompressed_data_length
            )

            data_to_add = decompressed_data
            added_data_start_offset = decompressed_start_offset

            if decompressed_start_offset < minimum_offset:
                data_to_add = None

            if decompressed_start_offset < minimum_offset < decompressed_end_offset:
                data_add_offset = decompressed_end_offset - minimum_offset
                data_to_add = decompressed_data[-data_add_offset:]
                added_data_start_offset = decompressed_end_offset - data_add_offset

            if data_to_add and not cache_is_full:
                cache_parts.append(data_to_add)
                if self._cache_start_offset is None:
                    self._cache_start_offset = added_data_start_offset
                if self._cache_end_offset is None:
                    self._cache_end_offset = self._cache_start_offset + len(data_to_add)
                else:
                    self._cache_end_offset += len(data_to_add)

                cache_is_full = self._IsCacheFull()

            # If there is no more data in the member, rewind to the end of the
            # compressed data section.
            if self._decompressor_state.eof:
                unused_data = self._decompressor_state.GetUnusedData()
                if unused_data:
                    seek_offset = self._decompressor_state.last_read - len(unused_data)
                    file_object.seek(seek_offset, os.SEEK_SET)
                self._ResetDecompressorState()
                break

        self._cache = b"".join(cache_parts)

    def _ReadCString(self, file_object):
        """Reads a NUL-terminated ISO-8859-1 string from a gzip member header.

        Args:
          file_object (FileIO): file-like object to read from.

        Returns:
          str: decoded string without the trailing NUL byte.

        Raises:
          FileFormatError: if no NUL terminator is found within the size limit.
        """
        start_offset = file_object.get_offset()
        chunks = []
        total_read = 0

        while total_read < self._MAXIMUM_CSTRING_SIZE:
            read_size = min(
                self._CSTRING_READ_SIZE, self._MAXIMUM_CSTRING_SIZE - total_read
            )
            chunk = file_object.read(read_size)
            if not chunk:
                raise errors.FileFormatError("Unterminated string in gzip header.")

            terminator_index = chunk.find(b"\x00")
            if terminator_index != -1:
                chunks.append(chunk[:terminator_index])
                file_object.seek(
                    start_offset + total_read + terminator_index + 1, os.SEEK_SET
                )
                return b"".join(chunks).decode("iso-8859-1")

            chunks.append(chunk)
            total_read += len(chunk)

        raise errors.FileFormatError("Gzip header string exceeds maximum length.")

    def _ReadMemberHeader(self, file_object):
        """Reads a member header.

        Args:
          file_object (FileIO): file-like object to read from.

        Raises:
          FileFormatError: if the member header cannot be read.
        """
        file_offset = file_object.get_offset()
        member_header, _ = self._ReadStructureFromFileObject(
            file_object, file_offset, self._MEMBER_HEADER
        )

        if member_header.signature != self._GZIP_SIGNATURE:
            raise errors.FileFormatError(
                f"Unsupported signature: 0x{member_header.signature:04x}."
            )

        if member_header.compression_method != self._COMPRESSION_METHOD_DEFLATE:
            raise errors.FileFormatError(
                (
                    f"Unsupported compression method: "
                    f"{member_header.compression_method:d}."
                )
            )

        if member_header.flags & self._FLAGS_RESERVED:
            raise errors.FileFormatError(
                f"Unsupported flags: 0x{member_header.flags:02x}."
            )

        self.modification_time = member_header.modification_time
        self.operating_system = member_header.operating_system

        if member_header.flags & self._FLAG_FEXTRA:
            file_offset = file_object.get_offset()
            extra_field_data_size, _ = self._ReadStructureFromFileObject(
                file_object, file_offset, self._UINT16LE
            )

            extra_field_end_offset = file_object.get_offset() + extra_field_data_size
            if extra_field_end_offset > file_object.get_size():
                raise errors.FileFormatError("Unable to read extra field data.")

            file_object.seek(extra_field_data_size, os.SEEK_CUR)

        if member_header.flags & self._FLAG_FNAME:
            self.original_filename = self._ReadCString(file_object)

        if member_header.flags & self._FLAG_FCOMMENT:
            self.comment = self._ReadCString(file_object)

        if member_header.flags & self._FLAG_FHCRC:
            header_crc = file_object.read(2)
            if len(header_crc) != 2:
                raise errors.FileFormatError("Unable to read header CRC16.")

    def _ResetDecompressorState(self):
        """Resets the state of the internal decompression object."""
        self._decompressor_state = _GzipDecompressorState(self._compressed_data_start)

    def FlushCache(self):
        """Empties the cache that holds cached decompressed data."""
        self._cache = b""
        self._cache_start_offset = None
        self._cache_end_offset = None
        self._ResetDecompressorState()

    def ReadAtOffset(self, offset, size=None):
        """Reads a byte string from the gzip member at the specified offset.

        The function will read a byte string of the specified size or
        all of the remaining data if no size was specified.

        Args:
          offset (int): offset within the uncompressed data in this member to
              read from.
          size (Optional[int]): maximum number of bytes to read, where None
              represents all remaining data, to a maximum of the uncompressed
              cache size.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed.
          ValueError: if a negative read size or offset is specified.
        """
        if size is not None and size < 0:
            raise ValueError(f"Unsupported size value: {size!s}")

        if offset < 0:
            raise ValueError(f"Unsupported offset value: {offset!s}")

        if size == 0 or offset >= self.uncompressed_data_size:
            return b""

        if (
            self._cache_start_offset is None
            or offset >= self._cache_end_offset
            or offset < self._cache_start_offset
        ):
            if self._cache_start_offset is not None:
                if offset < self._cache_start_offset:
                    self.FlushCache()
                else:
                    self._cache = b""
                    self._cache_start_offset = None
                    self._cache_end_offset = None
            self._LoadDataIntoCache(self._file_object, offset)

        if self._cache_start_offset is None:
            return b""

        cache_offset = offset - self._cache_start_offset
        if not size:
            return self._cache[cache_offset:]

        return self._cache[cache_offset : cache_offset + size]


class GzipCompressedStream:
    """File-like object of a gzip compressed stream (file).

    The gzip file format is defined in RFC1952:
    https://datatracker.ietf.org/doc/html/rfc1952

    Attributes:
      uncompressed_data_size (int): total size of the decompressed data stored
          in the gzip file.
    """

    # The maximum number of gzip members supported in a single stream.
    _MAXIMUM_NUMBER_OF_MEMBERS = 4096

    # The maximum size of the data read when checking for trailing padding.
    _MAXIMUM_PADDING_READ_SIZE = 64 * 1024

    # The maximum combined uncompressed data cache size across all members.
    _MAXIMUM_TOTAL_CACHE_SIZE = 2 * 1024 * 1024

    # The maximum total uncompressed data size allowed across all members.
    _MAXIMUM_UNCOMPRESSED_DATA_SIZE = 1024 * 1024 * 1024

    def __init__(self):
        """Initializes a file-like object."""
        super().__init__()
        self._active_member = None
        self._current_offset = 0
        self._file_object = None
        self._member_end_offsets = []
        self._members = []
        self._non_empty_members = []

        self.uncompressed_data_size = 0

    @property
    def members(self):
        """List[GzipMember]: members in the file."""
        return list(self._members)

    def _GetMemberForOffset(self, offset):
        """Finds the member whose data includes the provided offset.

        Args:
          offset (int): offset in the uncompressed data to find the
              containing member for.

        Returns:
          GzipMember: gzip file member or None if not available.

        Raises:
          ValueError: if the provided offset is outside of the bounds of the
              uncompressed data.
        """
        if offset < 0 or offset >= self.uncompressed_data_size:
            raise ValueError(
                (
                    f"Offset: {offset:d} is larger than file size: "
                    f"{self.uncompressed_data_size:d}."
                )
            )

        member_index = bisect.bisect_right(self._member_end_offsets, offset)
        if member_index < len(self._non_empty_members):
            return self._non_empty_members[member_index]

        return None

    def _IsZeroPadding(self, file_object, offset, file_size):
        """Determines if the remaining data in the file only contains 0-byte values.

        Args:
          file_object (FileIO): file-like object that contains the gzip compressed
              stream.
          offset (int): offset of the remaining data in the file-like object.
          file_size (int): size of the file-like object.

        Returns:
          bool: True if the remaining data only contains 0-byte values.
        """
        file_object.seek(offset, os.SEEK_SET)

        while offset < file_size:
            read_size = min(file_size - offset, self._MAXIMUM_PADDING_READ_SIZE)
            data = file_object.read(read_size)
            if not data or data.count(0) != len(data):
                return False

            offset += len(data)

        return True

    def Open(self, file_object):
        """Opens the file-like object defined by path specification.

        Args:
          file_object (FileIO): file-like object that contains the gzip compressed
              stream.

        Raises:
          FileFormatError: if the gzip stream exceeds the maximum number of
              members or contains invalid data.
          OSError: if the file-like object could not be opened.
        """
        file_size = file_object.get_size()

        file_object.seek(0, os.SEEK_SET)

        self._active_member = None
        self._file_object = None
        self._member_end_offsets = []
        self._members = []
        self._non_empty_members = []
        self._current_offset = 0
        self.uncompressed_data_size = 0

        remaining_cache_budget = self._MAXIMUM_TOTAL_CACHE_SIZE
        uncompressed_data_offset = 0
        next_member_offset = 0

        if file_size == 0:
            raise errors.FileFormatError("Empty gzip stream.")

        succeeded = False
        try:
            while next_member_offset < file_size:
                # Trailing 0-byte values after the last member are considered padding,
                # which is consistent with the behavior of gunzip.
                if next_member_offset > 0:
                    file_object.seek(next_member_offset, os.SEEK_SET)
                    first_byte = file_object.read(1)
                    if first_byte == b"\x00" and self._IsZeroPadding(
                        file_object, next_member_offset, file_size
                    ):
                        break

                if len(self._members) >= self._MAXIMUM_NUMBER_OF_MEMBERS:
                    raise errors.FileFormatError(
                        (
                            f"Number of gzip members exceeds maximum: "
                            f"{self._MAXIMUM_NUMBER_OF_MEMBERS:d}."
                        )
                    )

                remaining_uncompressed_size = (
                    self._MAXIMUM_UNCOMPRESSED_DATA_SIZE - self.uncompressed_data_size
                )
                member = GzipMember(
                    file_object,
                    next_member_offset,
                    uncompressed_data_offset,
                    cache_budget=remaining_cache_budget,
                    maximum_uncompressed_size=remaining_uncompressed_size,
                )
                self._members.append(member)
                if member.uncompressed_data_size > 0:
                    uncompressed_data_offset += member.uncompressed_data_size
                    self._member_end_offsets.append(uncompressed_data_offset)
                    self._non_empty_members.append(member)
                    self.uncompressed_data_size += member.uncompressed_data_size

                    if remaining_cache_budget > 0:
                        if (
                            self.uncompressed_data_size
                            >= self._MAXIMUM_TOTAL_CACHE_SIZE
                        ):
                            remaining_cache_budget = 0
                            for cached_member in self._non_empty_members:
                                cached_member.FlushCache()
                        else:
                            remaining_cache_budget = max(
                                0,
                                self._MAXIMUM_TOTAL_CACHE_SIZE
                                - self.uncompressed_data_size,
                            )

                next_member_offset = member.member_end_offset

            self._file_object = file_object
            succeeded = True
        finally:
            if not succeeded:
                self.close()

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def close(self):
        """Closes the file-like object."""
        self._active_member = None
        self._current_offset = 0
        self._member_end_offsets = []
        self._members = []
        self._non_empty_members = []
        self.uncompressed_data_size = 0
        if self._file_object:
            self._file_object = None

    def read(self, size=None):
        """Reads a byte string from the gzip file at the current offset.

        The function will read a byte string up to the specified size or
        all of the remaining data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None or negative
              is all remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed or the file has not been opened.
        """
        if not self._file_object:
            raise OSError("Not opened.")

        if size == 0 or self._current_offset >= self.uncompressed_data_size:
            return b""

        if size is None or size < 0:
            remaining_size = self.uncompressed_data_size - self._current_offset
        else:
            remaining_size = min(
                size, self.uncompressed_data_size - self._current_offset
            )

        data_parts = []
        while remaining_size > 0 and self._current_offset < self.uncompressed_data_size:
            member = self._GetMemberForOffset(self._current_offset)
            if (
                self._active_member is not None
                and self._active_member is not member
                and self.uncompressed_data_size >= self._MAXIMUM_TOTAL_CACHE_SIZE
            ):
                self._active_member.FlushCache()
            self._active_member = member

            member_offset = self._current_offset - member.uncompressed_data_offset

            data_read = member.ReadAtOffset(member_offset, remaining_size)
            if not data_read:
                break

            self._current_offset += len(data_read)
            remaining_size -= len(data_read)
            data_parts.append(data_read)

        return b"".join(data_parts)

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional[int]): value that indicates whether offset is an
              absolute or relative position within the file.

        Raises:
          OSError: if the seek failed or the file has not been opened.
        """
        if not self._file_object:
            raise OSError("Not opened.")

        if whence == os.SEEK_CUR:
            offset += self._current_offset
        elif whence == os.SEEK_END:
            offset += self.uncompressed_data_size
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
        if not self._file_object:
            raise OSError("Not opened.")

        return self._current_offset

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._file_object:
            raise OSError("Not opened.")

        return self.uncompressed_data_size
