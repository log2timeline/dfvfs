"""The decoder interface."""

import abc
import binascii

from dfvfs.lib import errors


class Decoder:
    """Decoder interface."""

    # pylint: disable=redundant-returns-doc

    @abc.abstractmethod
    def Decode(self, encoded_data, finalize=False):
        """Decodes the encoded data.

        Args:
          encoded_data (bytes): encoded data.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: decoded data and remaining encoded data.
        """


class BlockDecoder(Decoder):
    """Base class for fixed-block-size base decoders."""

    ENCODING_METHOD = None

    _BLOCK_SIZE = 1
    _DECODE_FUNCTION = None

    def __init__(self):
        """Initializes a block decoder."""
        super().__init__()
        self._seen_padding = False

    def _DecodeBlock(self, data_to_decode):
        """Decodes block-aligned bytes.

        Args:
          data_to_decode (bytes): block-aligned encoded data.

        Returns:
          bytes: decoded data.
        """
        # pylint: disable=not-callable
        return self._DECODE_FUNCTION(data_to_decode, casefold=False)

    def _PreprocessData(self, encoded_data):
        """Preprocesses raw encoded input before block splitting.

        Args:
          encoded_data (bytes): encoded data.

        Returns:
          bytes: cleaned encoded data.
        """
        return encoded_data

    def Decode(self, encoded_data, finalize=False):
        """Decodes the encoded data.

        Args:
          encoded_data (bytes): encoded data.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: decoded data and remaining encoded data.

        Raises:
          BackEndError: if the encoded stream cannot be decoded.
        """
        if not isinstance(encoded_data, (bytes, bytearray)):
            raise errors.BackEndError(
                f"Unable to decode {self.ENCODING_METHOD:s} stream with error: "
                f"Unsupported encoded data type."
            )

        encoded_data = self._PreprocessData(encoded_data)

        if self._seen_padding and encoded_data:
            raise errors.BackEndError(
                f"Unable to decode {self.ENCODING_METHOD:s} stream with error: "
                f"Excess data after padding."
            )

        remaining_data = b""
        data_to_decode = encoded_data
        if not finalize:
            remainder_size = len(encoded_data) % self._BLOCK_SIZE
            if remainder_size:
                remaining_data = encoded_data[-remainder_size:]
                data_to_decode = encoded_data[:-remainder_size]

        if not data_to_decode:
            return b"", remaining_data

        try:
            decoded_data = self._DecodeBlock(data_to_decode)
        except (TypeError, binascii.Error) as exception:
            raise errors.BackEndError(
                f"Unable to decode {self.ENCODING_METHOD:s} stream with error: "
                f"{exception!s}."
            )

        if b"=" in data_to_decode:
            self._seen_padding = True
            if remaining_data:
                raise errors.BackEndError(
                    f"Unable to decode {self.ENCODING_METHOD:s} stream with error: "
                    f"Excess data after padding."
                )

        return decoded_data, remaining_data
