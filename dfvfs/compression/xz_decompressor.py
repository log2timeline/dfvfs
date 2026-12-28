"""The LZMA and XZ decompressor implementations."""

import lzma

from dfvfs.compression import decompressor
from dfvfs.compression import manager
from dfvfs.lib import definitions
from dfvfs.lib import errors


class XZDecompressor(decompressor.Decompressor):
    """XZ decompressor using lzma."""

    COMPRESSION_METHOD = definitions.COMPRESSION_METHOD_XZ

    _FORMAT = lzma.FORMAT_XZ
    _MAXIMUM_MEMORY_LIMIT = 256 * 1024 * 1024

    def __init__(self):
        """Initializes a decompressor."""
        super().__init__()
        self._lzma_decompressor = lzma.LZMADecompressor(
            format=self._FORMAT, memlimit=self._MAXIMUM_MEMORY_LIMIT
        )

    @property
    def eof(self):
        """bool: True if the end of the compressed stream has been reached."""
        return self._lzma_decompressor.eof

    @property
    def needs_input(self):
        """bool: True if more compressed input is needed to produce output."""
        return self._lzma_decompressor.needs_input

    def Decompress(self, compressed_data, max_length=None):
        """Decompresses the compressed data.

        Args:
          compressed_data (bytes): compressed data.
          max_length (Optional[int]): maximum number of uncompressed bytes to
              return, where None or 0 represents unlimited.

        Returns:
          tuple[bytes, bytes]: uncompressed data and remaining compressed data.

        Raises:
          BackEndError: if the XZ or LZMA compressed stream cannot be
              decompressed.
        """
        try:
            if max_length is not None and max_length > 0:
                uncompressed_data = self._lzma_decompressor.decompress(
                    compressed_data, max_length=max_length
                )
            else:
                uncompressed_data = self._lzma_decompressor.decompress(compressed_data)

            remaining_compressed_data = getattr(
                self._lzma_decompressor, "unused_data", b""
            )

        except (EOFError, OSError, lzma.LZMAError) as exception:
            compression_method = self.COMPRESSION_METHOD.upper()
            raise errors.BackEndError(
                (
                    f"Unable to decompress {compression_method:s} compressed stream "
                    f"with error: {exception!s}."
                )
            )

        return uncompressed_data, remaining_compressed_data


class LZMADecompressor(XZDecompressor):
    """LZMA decompressor using lzma."""

    COMPRESSION_METHOD = definitions.COMPRESSION_METHOD_LZMA

    _FORMAT = lzma.FORMAT_ALONE


manager.CompressionManager.RegisterDecompressors([LZMADecompressor, XZDecompressor])
