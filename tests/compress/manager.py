#!/usr/bin/env python3
"""Tests for the compression manager."""

import unittest

from dfvfs.compression import bzip2_decompressor
from dfvfs.compression import decompressor
from dfvfs.compression import manager
from dfvfs.lib import definitions

from tests import test_lib as shared_test_lib


class TestDecompressor(decompressor.Decompressor):
    """Test decompressor."""

    COMPRESSION_METHOD = "test"

    def Decompress(self, compressed_data, max_length=None):
        """Decompresses the compressed data.

        Args:
          compressed_data (bytes): compressed data.
          max_length (Optional[int]): maximum number of uncompressed bytes to
              return.

        Returns:
          tuple[bytes, bytes]: uncompressed data and remaining compressed data.
        """
        return b"", b""


class CompressionManagerTest(shared_test_lib.BaseTestCase):
    """Compression manager tests."""

    # pylint: disable=protected-access

    def testDecompressorRegistration(self):
        """Tests the RegisterDecompressor and DeregisterDecompressor functions."""
        number_of_decompressors = len(manager.CompressionManager._decompressors)

        manager.CompressionManager.RegisterDecompressor(TestDecompressor)
        self.assertEqual(
            len(manager.CompressionManager._decompressors), number_of_decompressors + 1
        )

        with self.assertRaises(KeyError):
            manager.CompressionManager.RegisterDecompressor(TestDecompressor)

        manager.CompressionManager.DeregisterDecompressor(TestDecompressor)
        self.assertEqual(
            len(manager.CompressionManager._decompressors), number_of_decompressors
        )

        with self.assertRaises(KeyError):
            manager.CompressionManager.DeregisterDecompressor(TestDecompressor)

    def testGetAndHasDecompressor(self):
        """Tests the GetDecompressor and HasDecompressor functions."""
        self.assertTrue(
            manager.CompressionManager.HasDecompressor(
                definitions.COMPRESSION_METHOD_BZIP2
            )
        )
        self.assertFalse(manager.CompressionManager.HasDecompressor("bogus"))
        self.assertFalse(manager.CompressionManager.HasDecompressor(None))
        self.assertFalse(manager.CompressionManager.HasDecompressor(123))

        decompressor_object = manager.CompressionManager.GetDecompressor(
            definitions.COMPRESSION_METHOD_BZIP2
        )
        self.assertIsInstance(decompressor_object, bzip2_decompressor.BZIP2Decompressor)

        self.assertIsNone(manager.CompressionManager.GetDecompressor("bogus"))
        self.assertIsNone(manager.CompressionManager.GetDecompressor(None))
        self.assertIsNone(manager.CompressionManager.GetDecompressor(123))


if __name__ == "__main__":
    unittest.main()
