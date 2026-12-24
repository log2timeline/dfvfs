#!/usr/bin/env python3
"""Tests for the zlib decompressor object."""

import unittest

from dfvfs.compression import zlib_decompressor
from dfvfs.lib import errors

from tests.compress import test_lib


class ZlibDecompressorTestCase(test_lib.DecompressorTestCase):
    """Tests for the zlib decompressor object."""

    def testDecompress(self):
        """Tests the Decompress method."""
        decompressor = zlib_decompressor.ZlibDecompressor()

        compressed_data = (
            b"x\x9c\x0b\xc9\xc8,V\x00\xa2D\x85\x92\xd4\xe2\x12=\x00)\x97\x05$"
        )

        uncompressed_data, _ = decompressor.Decompress(compressed_data)
        expected_uncompressed_data = b"This is a test."
        self.assertEqual(uncompressed_data, expected_uncompressed_data)
        self.assertTrue(decompressor.eof)

        # Calling Decompress after EOF raises BackEndError.
        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(b"more")

        # Bounded max_length decompression returns unconsumed_tail until EOF.
        bounded_decompressor = zlib_decompressor.ZlibDecompressor()
        chunks = []
        remaining = compressed_data + b"TRAIL"
        while not bounded_decompressor.eof:
            chunk, remaining = bounded_decompressor.Decompress(remaining, max_length=4)
            self.assertLessEqual(len(chunk), 4)
            chunks.append(chunk)
        self.assertEqual(b"".join(chunks), expected_uncompressed_data)
        self.assertEqual(bounded_decompressor.unused_data, b"TRAIL")

        decompressor = zlib_decompressor.ZlibDecompressor()

        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(b"This is a test.")


class DeflateDecompressorTestCase(test_lib.DecompressorTestCase):
    """Tests for the zlib decompressor object."""

    def testDecompress(self):
        """Tests the Decompress method."""
        decompressor = zlib_decompressor.DeflateDecompressor()

        compressed_data = b"\x0b\xc9\xc8,V\x00\xa2D\x85\x92\xd4\xe2\x12=\x00)\x97\x05$"

        uncompressed_data, _ = decompressor.Decompress(compressed_data)
        expected_uncompressed_data = b"This is a test."
        self.assertEqual(uncompressed_data, expected_uncompressed_data)

        decompressor = zlib_decompressor.DeflateDecompressor()

        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(b"This is a test.")


if __name__ == "__main__":
    unittest.main()
