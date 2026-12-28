"""The base32 decoder implementation."""

import base64

from dfvfs.encoding import decoder
from dfvfs.encoding import manager
from dfvfs.lib import definitions


class Base32Decoder(decoder.BlockDecoder):
    """Base32 decoder using base64."""

    ENCODING_METHOD = definitions.ENCODING_METHOD_BASE32

    _BLOCK_SIZE = 8
    _DECODE_FUNCTION = staticmethod(base64.b32decode)


manager.EncodingManager.RegisterDecoder(Base32Decoder)
