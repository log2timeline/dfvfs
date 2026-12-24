"""Seekable GZIP (SGZIP) storage media image file."""

import os

from dtfabric import errors as dtfabric_errors
from dtfabric.runtime import data_maps as dtfabric_data_maps
from dtfabric.runtime import fabric as dtfabric_fabric

from dfvfs.compression import zlib_decompressor
from dfvfs.lib import data_format
from dfvfs.lib import errors


class SGZIPImageFile(data_format.DataFormat):
    """File-like object of a Seekable GZIP (SGZIP) storage media image file.

    The SGZIP format, as used by PyFlag, stores the media data in blocks of
    a fixed size, where each block is compressed individually using zlib.
    The file consists of:

    * file header: signature "sgz", 32-bit block size and the compression
      method "gzip";
    * for every block a 32-bit compressed data size followed by the zlib
      compressed data of the block, where the last block contains no data;
    * end of blocks marker;
    * index: an array of 64-bit cumulative compressed data sizes, one per block;
    * index footer: 32-bit number of index entries and signature "sgzidx".

    Attributes:
      block_size (int): size of an uncompressed block.
      media_size (int): size of the media data.
      number_of_blocks (int): number of blocks.
    """

    _DATA_TYPE_FABRIC_DEFINITION_FILE = os.path.join(
        os.path.dirname(__file__), "sgzipfile.yaml"
    )

    with open(_DATA_TYPE_FABRIC_DEFINITION_FILE, "rb") as file_object:
        _DATA_TYPE_FABRIC_DEFINITION = file_object.read()

    _DATA_TYPE_FABRIC = dtfabric_fabric.DataTypeFabric(
        yaml_definition=_DATA_TYPE_FABRIC_DEFINITION
    )

    _FILE_HEADER = _DATA_TYPE_FABRIC.CreateDataTypeMap("sgzip_file_header")

    _FILE_HEADER_SIZE = _FILE_HEADER.GetSizeHint()

    _INDEX = _DATA_TYPE_FABRIC.CreateDataTypeMap("sgzip_index")

    _INDEX_FOOTER = _DATA_TYPE_FABRIC.CreateDataTypeMap("sgzip_index_footer")

    _INDEX_FOOTER_SIZE = _INDEX_FOOTER.GetSizeHint()

    _COMPRESSION_METHOD = b"gzip"

    _FILE_SIGNATURE = b"sgz"

    _INDEX_SIGNATURE = b"sgzidx"

    # Size of the compressed data size value that precedes every block.
    _BLOCK_HEADER_SIZE = 4

    # Maximum supported uncompressed block size.
    _MAXIMUM_BLOCK_SIZE = 16 * 1024 * 1024

    def __init__(self):
        """Initializes a file-like object."""
        super().__init__()
        self._block_offsets = []
        self._cached_block_data = b""
        self._cached_block_number = None
        self._current_offset = 0
        self._file_object = None
        self._last_data_block_number = None

        self.block_size = None
        self.media_size = 0
        self.number_of_blocks = 0

    def _ReadBlock(self, block_number):
        """Reads and decompresses a block.

        Args:
          block_number (int): number of the block.

        Returns:
          bytes: uncompressed block data.

        Raises:
          OSError: if the block cannot be read or decompressed.
        """
        if block_number == self._cached_block_number:
            return self._cached_block_data

        compressed_data_offset, compressed_data_size = self._block_offsets[block_number]

        try:
            compressed_data = self._ReadData(
                self._file_object, compressed_data_offset, compressed_data_size
            )

            # Limit the size of the uncompressed data, where 1 additional byte is
            # used to detect a block that exceeds the block size.
            decompressor = zlib_decompressor.ZlibDecompressor()
            block_data, _ = decompressor.Decompress(
                compressed_data, max_length=self.block_size + 1
            )

        except (errors.BackEndError, errors.FileFormatError) as exception:
            raise OSError(
                f"Unable to read block: {block_number:d} with error: {exception!s}"
            )

        if len(block_data) > self.block_size:
            raise OSError(
                (
                    f"Size of uncompressed data of block: {block_number:d} exceeds "
                    f"block size."
                )
            )

        if not decompressor.eof:
            raise OSError(f"Truncated compressed data of block: {block_number:d}.")

        if (
            self._last_data_block_number is not None
            and block_number < self._last_data_block_number
            and len(block_data) != self.block_size
        ):
            raise OSError(
                (
                    f"Size of uncompressed data of block: {block_number:d} is less "
                    f"than block size."
                )
            )

        self._cached_block_data = block_data
        self._cached_block_number = block_number

        return block_data

    def _ReadFileHeader(self, file_object):
        """Reads the file header.

        Args:
          file_object (FileIO): file-like object.

        Raises:
          FileFormatError: if the file header cannot be read.
        """
        file_header, _ = self._ReadStructureFromFileObject(
            file_object, 0, self._FILE_HEADER
        )

        if file_header.signature != self._FILE_SIGNATURE:
            raise errors.FileFormatError("Unsupported file signature.")

        if file_header.compression_method != self._COMPRESSION_METHOD:
            raise errors.FileFormatError("Unsupported compression method.")

        if file_header.block_size == 0 or (
            file_header.block_size > self._MAXIMUM_BLOCK_SIZE
        ):
            raise errors.FileFormatError(
                f"Unsupported block size: {file_header.block_size:d}."
            )

        self.block_size = file_header.block_size

    def _ReadIndex(self, file_object, file_size):
        """Reads the index.

        Args:
          file_object (FileIO): file-like object.
          file_size (int): size of the file.

        Raises:
          FileFormatError: if the index cannot be read.
        """
        index_footer_offset = file_size - self._INDEX_FOOTER_SIZE
        if index_footer_offset < self._FILE_HEADER_SIZE:
            raise errors.FileFormatError("File too small to contain an index.")

        index_footer, _ = self._ReadStructureFromFileObject(
            file_object, index_footer_offset, self._INDEX_FOOTER
        )

        if index_footer.signature != self._INDEX_SIGNATURE:
            raise errors.FileFormatError("Unsupported index signature.")

        number_of_index_entries = index_footer.number_of_index_entries
        index_size = number_of_index_entries * 8
        index_offset = index_footer_offset - index_size

        if number_of_index_entries == 0 or index_offset < self._FILE_HEADER_SIZE:
            raise errors.FileFormatError(
                f"Unsupported number of index entries: {number_of_index_entries:d}."
            )

        index_data = self._ReadData(file_object, index_offset, index_size)

        context = dtfabric_data_maps.DataTypeMapContext(
            values={"number_of_index_entries": number_of_index_entries}
        )

        try:
            index = self._INDEX.MapByteStream(index_data, context=context)
        except dtfabric_errors.MappingError as exception:
            raise errors.FileFormatError(
                f"Unable to map index data with error: {exception!s}"
            )

        compressed_data_start_offset = 0
        file_offset = self._FILE_HEADER_SIZE

        for block_number, compressed_data_end_offset in enumerate(index):
            if compressed_data_end_offset < compressed_data_start_offset:
                raise errors.FileFormatError(f"Invalid index entry: {block_number:d}.")

            compressed_data_size = (
                compressed_data_end_offset - compressed_data_start_offset
            )
            file_offset += self._BLOCK_HEADER_SIZE

            if file_offset + compressed_data_size > index_offset:
                raise errors.FileFormatError(
                    f"Invalid index entry: {block_number:d} value out of bounds."
                )

            self._block_offsets.append((file_offset, compressed_data_size))

            compressed_data_start_offset = compressed_data_end_offset
            file_offset += compressed_data_size

        self.number_of_blocks = number_of_index_entries

    def Open(self, file_object):
        """Opens the file-like object.

        Args:
          file_object (FileIO): file-like object that contains the SGZIP storage
              media image.

        Raises:
          OSError: if the file-like object could not be opened.
        """
        self.close()

        try:
            self._ReadFileHeader(file_object)
            self._ReadIndex(file_object, file_object.get_size())

            self._file_object = file_object

            # The media size is not stored in the file and is determined from
            # the size of the last block that contains data.
            for block_number in range(self.number_of_blocks - 1, -1, -1):
                block_data = self._ReadBlock(block_number)
                if block_data:
                    self._last_data_block_number = block_number
                    self.media_size = (block_number * self.block_size) + len(block_data)
                    break

        except (errors.FileFormatError, OSError) as exception:
            self.close()
            raise OSError(f"Unable to open SGZIP image with error: {exception!s}")

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def close(self):
        """Closes the file-like object."""
        self._block_offsets = []
        self._cached_block_data = b""
        self._cached_block_number = None
        self._current_offset = 0
        self._file_object = None
        self._last_data_block_number = None

        self.block_size = None
        self.media_size = 0
        self.number_of_blocks = 0

    def read(self, size=None):
        """Reads a byte string from the SGZIP image at the current offset.

        The function will read a byte string up to the specified size or
        all of the remaining data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None is all
              remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed or the file has not been opened.
        """
        if not self._file_object:
            raise OSError("Not opened.")

        if size is not None and size < 0:
            raise OSError(f"Unsupported size value: {size!s}")

        if self._current_offset >= self.media_size:
            return b""

        if size is None or self._current_offset + size > self.media_size:
            size = self.media_size - self._current_offset

        data_segments = []
        while size > 0:
            block_number, block_offset = divmod(self._current_offset, self.block_size)

            block_data = self._ReadBlock(block_number)

            data_segment = block_data[block_offset : block_offset + size]
            if not data_segment:
                break

            data_segments.append(data_segment)

            data_segment_size = len(data_segment)
            self._current_offset += data_segment_size
            size -= data_segment_size

        return b"".join(data_segments)

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional(int)): value that indicates whether offset is an absolute
              or relative position within the file.

        Raises:
          OSError: if the seek failed or the file has not been opened.
        """
        if not self._file_object:
            raise OSError("Not opened.")

        if whence == os.SEEK_CUR:
            offset += self._current_offset
        elif whence == os.SEEK_END:
            offset += self.media_size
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

        return self.media_size
