#!/usr/bin/env python3
"""Tests for the base16 decoder object."""

import unittest

from dfvfs.encoding import base16_decoder
from dfvfs.lib import errors

from tests.encoding import test_lib


class Base16DecoderTestCase(test_lib.DecoderTestCase):
    """Tests for the base16 decoder object."""

    def testDecode(self):
        """Tests the Decode method."""
        decoder = base16_decoder.Base16Decoder()

        decoded_data, remaining_data = decoder.Decode(b"0102030405060708")
        expected_decoded_data = b"\x01\x02\x03\x04\x05\x06\x07\x08"
        self.assertEqual(decoded_data, expected_decoded_data)
        self.assertEqual(remaining_data, b"")

        # Chunked streaming across odd boundaries and empty input.
        decoder = base16_decoder.Base16Decoder()
        self.assertEqual(decoder.Decode(b""), (b"", b""))
        decoded_chunk_1, remaining_1 = decoder.Decode(b"010", finalize=False)
        self.assertEqual(decoded_chunk_1, b"\x01")
        self.assertEqual(remaining_1, b"0")
        decoded_chunk_2, remaining_2 = decoder.Decode(
            remaining_1 + b"203", finalize=True
        )
        self.assertEqual(decoded_chunk_2, b"\x02\x03")
        self.assertEqual(remaining_2, b"")

        decoder = base16_decoder.Base16Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"\x01\x02\x03\x04\x05\x06\x07\x08")


if __name__ == "__main__":
    unittest.main()
