"""The base64 decoder implementation."""

import base64

from dfvfs.encoding import decoder
from dfvfs.encoding import manager
from dfvfs.lib import definitions


class Base64Decoder(decoder.BlockDecoder):
    """Base64 decoder using base64."""

    ENCODING_METHOD = definitions.ENCODING_METHOD_BASE64

    _BLOCK_SIZE = 4

    def _DecodeBlock(self, data_to_decode):
        """Decodes block-aligned base64 bytes.

        Args:
          data_to_decode (bytes): block-aligned encoded data.

        Returns:
          bytes: decoded data.
        """
        return base64.b64decode(data_to_decode, validate=True)

    def _PreprocessData(self, encoded_data):
        """Strips ASCII whitespace from base64 input.

        Args:
          encoded_data (bytes): encoded data.

        Returns:
          bytes: cleaned encoded data.
        """
        return encoded_data.translate(None, b" \t\r\n")


manager.EncodingManager.RegisterDecoder(Base64Decoder)
