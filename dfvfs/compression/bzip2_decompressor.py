"""The BZIP2 decompressor implementation."""

import bz2

from dfvfs.compression import decompressor
from dfvfs.compression import manager
from dfvfs.lib import definitions
from dfvfs.lib import errors


class BZIP2Decompressor(decompressor.Decompressor):
    """BZIP2 decompressor using bz2."""

    COMPRESSION_METHOD = definitions.COMPRESSION_METHOD_BZIP2

    def __init__(self):
        """Initializes a decompressor."""
        super().__init__()
        self._bz2_decompressor = bz2.BZ2Decompressor()

    @property
    def eof(self):
        """bool: True if the end of the compressed stream has been reached."""
        return self._bz2_decompressor.eof

    @property
    def needs_input(self):
        """bool: True if more compressed input is needed to produce output."""
        return self._bz2_decompressor.needs_input

    def Decompress(self, compressed_data, max_length=None):
        """Decompresses the compressed data.

        The uncompressed data contains all the data that can be decompressed from
        the compressed data, such that the data of a truncated stream is returned
        even when no more compressed data follows.

        Args:
          compressed_data (bytes): compressed data.
          max_length (Optional[int]): maximum number of uncompressed bytes to
              return, where None or 0 represents unlimited.

        Returns:
          tuple[bytes, bytes]: uncompressed data and remaining compressed data.

        Raises:
          BackEndError: if the BZIP2 compressed stream cannot be decompressed.
        """
        try:
            if max_length is not None and max_length > 0:
                uncompressed_data_parts = [
                    self._bz2_decompressor.decompress(
                        compressed_data, max_length=max_length
                    )
                ]
                total_size = len(uncompressed_data_parts[0])

                while total_size < max_length and not self._bz2_decompressor.eof:
                    remaining_length = max_length - total_size
                    uncompressed_data_part = self._bz2_decompressor.decompress(
                        b"", max_length=remaining_length
                    )
                    if not uncompressed_data_part:
                        break

                    uncompressed_data_parts.append(uncompressed_data_part)
                    total_size += len(uncompressed_data_part)
            else:
                uncompressed_data_parts = [
                    self._bz2_decompressor.decompress(compressed_data)
                ]

                # bz2 can retain uncompressed data when all the compressed data was
                # consumed, which is only returned by a subsequent call.
                while not self._bz2_decompressor.eof:
                    uncompressed_data_part = self._bz2_decompressor.decompress(b"")
                    if not uncompressed_data_part:
                        break

                    uncompressed_data_parts.append(uncompressed_data_part)

            uncompressed_data = b"".join(uncompressed_data_parts)
            remaining_compressed_data = getattr(
                self._bz2_decompressor, "unused_data", b""
            )

        except (EOFError, OSError) as exception:
            raise errors.BackEndError(
                (
                    f"Unable to decompress BZIP2 compressed stream with error: "
                    f"{exception!s}."
                )
            )

        return uncompressed_data, remaining_compressed_data


manager.CompressionManager.RegisterDecompressor(BZIP2Decompressor)
