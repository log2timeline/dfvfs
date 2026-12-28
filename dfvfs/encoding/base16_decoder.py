"""The base16 decoder implementation."""

import base64

from dfvfs.encoding import decoder
from dfvfs.encoding import manager
from dfvfs.lib import definitions


class Base16Decoder(decoder.BlockDecoder):
    """Base16 decoder using base64."""

    ENCODING_METHOD = definitions.ENCODING_METHOD_BASE16

    _BLOCK_SIZE = 2
    _DECODE_FUNCTION = staticmethod(base64.b16decode)


manager.EncodingManager.RegisterDecoder(Base16Decoder)
