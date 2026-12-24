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

    def __init__(self):
        """Initializes a base64 decoder."""
        super().__init__()
        self._seen_padding = False

    def Decode(self, encoded_data, finalize=False):
        """Decode the encoded data.

        Args:
          encoded_data (bytes): encoded data.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: decoded data and remaining encoded data.

        Raises:
          BackEndError: if the base64 stream cannot be decoded.
        """
        try:
            cleaned_data = encoded_data.translate(None, b" \t\r\n")
        except (AttributeError, TypeError) as exception:
            raise errors.BackEndError(
                f"Unable to decode base64 stream with error: {exception!s}."
            )

        if self._seen_padding and cleaned_data:
            raise errors.BackEndError(
                "Unable to decode base64 stream with error: Excess data after padding."
            )

        remaining_data = b""
        data_to_decode = cleaned_data
        if not finalize:
            remainder_size = len(cleaned_data) % 4
            if remainder_size:
                remaining_data = cleaned_data[-remainder_size:]
                data_to_decode = cleaned_data[:-remainder_size]

        if not data_to_decode:
            return b"", remaining_data

        try:
            decoded_data = base64.b64decode(data_to_decode, validate=True)
        except (TypeError, binascii.Error) as exception:
            raise errors.BackEndError(
                f"Unable to decode base64 stream with error: {exception!s}."
            )

        if b"=" in data_to_decode:
            self._seen_padding = True
            if remaining_data:
                raise errors.BackEndError(
                    "Unable to decode base64 stream with error: "
                    "Excess data after padding."
                )

        return decoded_data, remaining_data


manager.EncodingManager.RegisterDecoder(Base64Decoder)
