"""The zlib and DEFLATE decompressor implementations."""

import zlib

from dfvfs.compression import decompressor
from dfvfs.compression import manager
from dfvfs.lib import definitions
from dfvfs.lib import errors


class ZlibDecompressor(decompressor.Decompressor):
    """DEFLATE with zlib data decompressor using zlib."""

    COMPRESSION_METHOD = definitions.COMPRESSION_METHOD_ZLIB

    def __init__(self, window_size=zlib.MAX_WBITS):
        """Initializes a decompressor.

        Args:
          window_size (Optional[int]): base two logarithm of the size of
              the compression history buffer (aka window size). When the value
              is negative, the standard zlib data header is suppressed.
        """
        super().__init__()
        self._has_buffered_output = False
        self._zlib_decompressor = zlib.decompressobj(window_size)

    @property
    def eof(self):
        """bool: True if the end of the compressed stream has been reached."""
        return self._zlib_decompressor.eof

    @property
    def needs_input(self):
        """bool: True if more compressed input is needed to produce output."""
        return (
            not self._zlib_decompressor.unconsumed_tail
            and not self._has_buffered_output
        )

    @property
    def unused_data(self):
        """bytes: data past the end of the compressed data."""
        return self._zlib_decompressor.unused_data

    def Decompress(self, compressed_data, max_length=None):
        """Decompresses the compressed data.

        Args:
          compressed_data (bytes): compressed data.
          max_length (Optional[int]): maximum number of uncompressed bytes to
              return, where None or 0 represents unlimited.

        Returns:
          tuple[bytes, bytes]: uncompressed data and remaining compressed data.

        Raises:
          BackEndError: if the zlib compressed stream cannot be decompressed.
        """
        if self._zlib_decompressor.eof:
            raise errors.BackEndError(
                "Unable to decompress zlib compressed stream: end of stream reached."
            )

        try:
            if max_length is not None and max_length > 0:
                uncompressed_data = self._zlib_decompressor.decompress(
                    compressed_data, max_length
                )
                self._has_buffered_output = (
                    len(uncompressed_data) == max_length
                    and not self._zlib_decompressor.eof
                )
                remaining_compressed_data = (
                    self._zlib_decompressor.unconsumed_tail
                    or self._zlib_decompressor.unused_data
                )
            else:
                uncompressed_data = self._zlib_decompressor.decompress(compressed_data)
                self._has_buffered_output = False
                remaining_compressed_data = getattr(
                    self._zlib_decompressor, "unused_data", b""
                )

        except zlib.error as exception:
            raise errors.BackEndError(
                (
                    f"Unable to decompress zlib compressed stream with error: "
                    f"{exception!s}."
                )
            )

        return uncompressed_data, remaining_compressed_data


class DeflateDecompressor(ZlibDecompressor):
    """DEFLATE without zlib data decompressor using zlib."""

    COMPRESSION_METHOD = definitions.COMPRESSION_METHOD_DEFLATE

    def __init__(self):
        """Initializes a decompressor."""
        super().__init__(window_size=-zlib.MAX_WBITS)


manager.CompressionManager.RegisterDecompressors(
    [DeflateDecompressor, ZlibDecompressor]
)
