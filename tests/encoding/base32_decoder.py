#!/usr/bin/env python3
"""Tests for the base32 decoder object."""

import unittest

from dfvfs.encoding import base32_decoder
from dfvfs.lib import errors

from tests.encoding import test_lib


class Base32DecoderTestCase(test_lib.DecoderTestCase):
    """Tests for the base32 decoder object."""

    def testDecode(self):
        """Tests the Decode method."""
        decoder = base32_decoder.Base32Decoder()

        decoded_data, remaining_data = decoder.Decode(b"AEBAGBAFAYDQQ===")
        expected_decoded_data = b"\x01\x02\x03\x04\x05\x06\x07\x08"
        self.assertEqual(decoded_data, expected_decoded_data)
        self.assertEqual(remaining_data, b"")

        # Chunked streaming across non-8-byte boundaries and empty input.
        decoder = base32_decoder.Base32Decoder()
        self.assertEqual(decoder.Decode(b""), (b"", b""))
        decoded_chunk_1, remaining_1 = decoder.Decode(b"AEBAGBAFA", finalize=False)
        self.assertEqual(decoded_chunk_1, b"\x01\x02\x03\x04\x05")
        self.assertEqual(remaining_1, b"A")
        decoded_chunk_2, remaining_2 = decoder.Decode(
            remaining_1 + b"YDQQ===", finalize=True
        )
        self.assertEqual(decoded_chunk_2, b"\x06\x07\x08")
        self.assertEqual(remaining_2, b"")

        decoder = base32_decoder.Base32Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"\x01\x02\x03\x04\x05\x06\x07\x08")

        # Excess data arriving in a later chunk after '=' padding is rejected.
        padded_decoder = base32_decoder.Base32Decoder()
        self.assertEqual(
            padded_decoder.Decode(b"MZXW6===", finalize=False), (b"foo", b"")
        )
        with self.assertRaises(errors.BackEndError):
            padded_decoder.Decode(b"MZXW6===", finalize=True)


if __name__ == "__main__":
    unittest.main()
