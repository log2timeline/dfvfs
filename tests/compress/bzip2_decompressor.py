#!/usr/bin/env python3
"""Tests for the bzip2 decompressor object."""

import bz2
import unittest

from dfvfs.compression import bzip2_decompressor
from dfvfs.lib import errors

from tests.compress import test_lib


class BZIP2DecompressorTestCase(test_lib.DecompressorTestCase):
    """Tests for the bzip2 decompressor object."""

    def testDecompress(self):
        """Tests the Decompress method."""
        decompressor = bzip2_decompressor.BZIP2Decompressor()

        compressed_data = (
            b'BZh91AY&SYa\x0e\xf5A\x00\x00\x02\x13\x80@\x01\x04\x00"`\x0c\x00 '
            b'\x00!\xa3M\x19\x082b\x18Q#\xa5\xc1"\xf1w$S\x85\t\x06\x10\xefT\x10'
        )

        uncompressed_data, _ = decompressor.Decompress(compressed_data)
        expected_uncompressed_data = b"This is a test."
        self.assertEqual(uncompressed_data, expected_uncompressed_data)
        self.assertTrue(decompressor.eof)

        # Bounded max_length decompression yields chunks until EOF.
        bounded_decompressor = bzip2_decompressor.BZIP2Decompressor()
        chunks = []
        remaining = compressed_data
        while not bounded_decompressor.eof:
            chunk, remaining = bounded_decompressor.Decompress(remaining, max_length=4)
            self.assertLessEqual(len(chunk), 4)
            chunks.append(chunk)
            if not bounded_decompressor.needs_input:
                remaining = b""
        self.assertEqual(b"".join(chunks), expected_uncompressed_data)

        # Test to trigger bz2 raising EOFError.
        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(b"This is a test.")

        # Test to trigger bz2 raising OSError.
        decompressor = bzip2_decompressor.BZIP2Decompressor()

        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(b"This is a test.")

    def testDecompressTruncatedStream(self):
        """Tests the Decompress method with a truncated stream."""
        uncompressed_data = b"".join(
            [f"{index:08d} line of test data\n".encode() for index in range(80000)]
        )
        # Remove the end-of-stream marker and stream checksum.
        compressed_data = bz2.compress(uncompressed_data)[:-10]

        for read_size in (1000, 4096, 16384, len(compressed_data)):
            decompressor = bzip2_decompressor.BZIP2Decompressor()

            uncompressed_data_parts = []
            for read_offset in range(0, len(compressed_data), read_size):
                uncompressed_data_part, remaining_compressed_data = (
                    decompressor.Decompress(
                        compressed_data[read_offset : read_offset + read_size]
                    )
                )
                self.assertEqual(remaining_compressed_data, b"")

                uncompressed_data_parts.append(uncompressed_data_part)

            self.assertEqual(b"".join(uncompressed_data_parts), uncompressed_data)

    def testDecompressCorruptStream(self):
        """Tests the Decompress method with a corrupt stream."""
        uncompressed_data = b"".join(
            [f"{index:08d} line of test data\n".encode() for index in range(80000)]
        )
        compressed_data = bytearray(bz2.compress(uncompressed_data))
        compressed_data[1000] ^= 0xFF

        decompressor = bzip2_decompressor.BZIP2Decompressor()

        with self.assertRaises(errors.BackEndError):
            decompressor.Decompress(bytes(compressed_data))


if __name__ == "__main__":
    unittest.main()
