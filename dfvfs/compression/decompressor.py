"""The decompressor interface."""

import abc


class Decompressor:
    """Decompressor interface."""

    # pylint: disable=redundant-returns-doc

    @property
    def eof(self):
        """bool: True if the end of the compressed stream has been reached."""
        return False

    @property
    def needs_input(self):
        """bool: True if more compressed input is needed to produce output."""
        return True

    @abc.abstractmethod
    def Decompress(self, compressed_data, max_length=None):
        """Decompresses the compressed data.

        Args:
          compressed_data (bytes): compressed data.
          max_length (Optional[int]): maximum number of uncompressed bytes to
              return, where None or 0 represents unlimited.

        Returns:
          tuple[bytes, bytes]: uncompressed data and remaining compressed data.
        """
