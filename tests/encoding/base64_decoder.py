#!/usr/bin/env python3
"""Tests for the base64 decoder object."""

import unittest

from dfvfs.encoding import base64_decoder
from dfvfs.lib import errors

from tests.encoding import test_lib


class Base64DecoderTestCase(test_lib.DecoderTestCase):
    """Tests for the base64 decoder object."""

    def testDecode(self):
        """Tests the Decode method."""
        decoder = base64_decoder.Base64Decoder()

        decoded_data, _ = decoder.Decode(b"AQIDBAUGBwg=")
        expected_decoded_data = b"\x01\x02\x03\x04\x05\x06\x07\x08"
        self.assertEqual(decoded_data, expected_decoded_data)

        decoder = base64_decoder.Base64Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"\x01\x02\x03\x04\x05\x06\x07\x08A")

        # Streaming across unaligned chunk boundaries with whitespace.
        decoder = base64_decoder.Base64Decoder()
        decoded_1, remaining_1 = decoder.Decode(b"AQID\r\nB")
        self.assertEqual(decoded_1, b"\x01\x02\x03")
        self.assertEqual(remaining_1, b"B")

        decoded_2, remaining_2 = decoder.Decode(remaining_1 + b"AUGBwg=", finalize=True)
        self.assertEqual(decoded_2, b"\x04\x05\x06\x07\x08")
        self.assertEqual(remaining_2, b"")

        # Non-base64 bytes are rejected with validate=True.
        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"\x01\x02\x03\x04\x05\x06\x07\x08", finalize=True)

        # Excess data arriving in a later chunk after '=' padding is rejected.
        padded_decoder = base64_decoder.Base64Decoder()
        self.assertEqual(
            padded_decoder.Decode(b"SGVsbG8=", finalize=False), (b"Hello", b"")
        )
        with self.assertRaises(errors.BackEndError):
            padded_decoder.Decode(b"SGVsbG8=", finalize=True)


if __name__ == "__main__":
    unittest.main()
