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

    def testDecodeWithIncompleteData(self):
        """Tests the Decode method with data split over multiple calls."""
        decoder = base64_decoder.Base64Decoder()

        decoded_data, remaining_data = decoder.Decode(b"AQIDBA")
        self.assertEqual(decoded_data, b"\x01\x02\x03")
        # typos:ignore
        self.assertEqual(remaining_data, b"BA")

        decoded_data, remaining_data = decoder.Decode(b"BAUGBwg=")
        self.assertEqual(decoded_data, b"\x04\x05\x06\x07\x08")
        self.assertEqual(remaining_data, b"")

    def testDecodeWithWhitespace(self):
        """Tests the Decode method with whitespace characters."""
        decoder = base64_decoder.Base64Decoder()

        decoded_data, remaining_data = decoder.Decode(b"AQ ID\r\nBA\tUG\nBw")
        self.assertEqual(decoded_data, b"\x01\x02\x03\x04\x05\x06")
        self.assertEqual(remaining_data, b"Bw")

        decoded_data, remaining_data = decoder.Decode(b"Bw\ng=\n")
        self.assertEqual(decoded_data, b"\x07\x08")
        self.assertEqual(remaining_data, b"")

        decoded_data, remaining_data = decoder.Decode(b"\r\n")
        self.assertEqual(decoded_data, b"")
        self.assertEqual(remaining_data, b"")

    def testDecodeWithInvalidCharacters(self):
        """Tests the Decode method with invalid characters."""
        decoder = base64_decoder.Base64Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"AQID!BAUG")

        decoder = base64_decoder.Base64Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"AQIDBA!")

    def testDecodeWithDataAfterPadding(self):
        """Tests the Decode method with data after padding."""
        decoder = base64_decoder.Base64Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"AQ==AQID")

        decoder = base64_decoder.Base64Decoder()

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"AQIDAQ==AQ")

        decoder = base64_decoder.Base64Decoder()

        decoded_data, _ = decoder.Decode(b"AQ==")
        self.assertEqual(decoded_data, b"\x01")

        with self.assertRaises(errors.BackEndError):
            decoder.Decode(b"AQID")


if __name__ == "__main__":
    unittest.main()
