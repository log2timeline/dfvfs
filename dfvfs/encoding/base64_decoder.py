"""The base64 decoder implementation."""

import base64
import binascii

from dfvfs.encoding import decoder
from dfvfs.encoding import manager
from dfvfs.lib import definitions
from dfvfs.lib import errors


class Base64Decoder(decoder.Decoder):
    """Base64 decoder using base64."""

    ENCODING_METHOD = definitions.ENCODING_METHOD_BASE64

    _BASE64_CHARACTERS = (
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
    )

    _WHITESPACE_CHARACTERS = b"\t\n\r "

    def __init__(self):
        """Initializes a decoder."""
        super().__init__()
        self._end_of_data = False

    def Decode(self, encoded_data):
        """Decode the encoded data.

        Whitespace characters, such as line breaks, are ignored. Only complete
        groups of 4 base64 characters are decoded, the characters of an
        incomplete group are returned as remaining encoded data.

        Args:
          encoded_data (byte): encoded data.

        Returns:
          tuple(bytes, bytes): decoded data and remaining encoded data.

        Raises:
          BackEndError: if the base64 stream cannot be decoded.
        """
        encoded_data = encoded_data.translate(None, self._WHITESPACE_CHARACTERS)
        if not encoded_data:
            return b"", b""

        if self._end_of_data:
            raise errors.BackEndError(
                "Unable to decode base64 stream with error: data after padding."
            )

        if encoded_data.translate(None, self._BASE64_CHARACTERS):
            raise errors.BackEndError(
                "Unable to decode base64 stream with error: invalid character."
            )

        encoded_data_size = len(encoded_data) - (len(encoded_data) % 4)
        remaining_encoded_data = encoded_data[encoded_data_size:]
        encoded_data = encoded_data[:encoded_data_size]

        try:
            decoded_data = base64.b64decode(encoded_data, validate=True)
        except (TypeError, binascii.Error) as exception:
            raise errors.BackEndError(
                f"Unable to decode base64 stream with error: {exception!s}."
            )

        if encoded_data.endswith(b"="):
            if remaining_encoded_data:
                raise errors.BackEndError(
                    "Unable to decode base64 stream with error: data after padding."
                )

            self._end_of_data = True

        return decoded_data, remaining_encoded_data


manager.EncodingManager.RegisterDecoder(Base64Decoder)
