#!/usr/bin/env python3
"""Tests for the Seekable GZIP (SGZIP) storage media image file."""

import os
import struct
import unittest
import zlib

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import sgzipfile
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class SGZIPImageFileTest(shared_test_lib.BaseTestCase):
    """Tests a SGZIP storage media image file-like object."""

    _BLOCK_SIZE = 16

    def _CreateFileObject(self, compressed_blocks, index=None):
        """Creates a file-like object of a SGZIP image.

        Args:
          compressed_blocks (list[bytes]): zlib compressed data of the blocks.
          index (Optional[list[int]]): index entries, where None indicates
              the index entries should be determined from the blocks.

        Returns:
          FakeFile: file-like object of the SGZIP image.
        """
        data_segments = [b"sgz", struct.pack("<I", self._BLOCK_SIZE), b"gzip"]
        block_end_offsets = []
        block_end_offset = 0
        for compressed_data in compressed_blocks:
            data_segments.extend(
                [struct.pack("<I", len(compressed_data)), compressed_data]
            )
            block_end_offset += len(compressed_data)
            block_end_offsets.append(block_end_offset)

        if index is None:
            index = block_end_offsets

        data_segments.append(struct.pack(f"<{len(index):d}Q", *index))
        data_segments.extend([struct.pack("<I", len(index)), b"sgzidx"])

        file_object = fake_file_io.FakeFile(
            context.Context(),
            fake_path_spec.FakePathSpec(location="/image.sgz"),
            b"".join(data_segments),
        )
        file_object.Open()

        return file_object

    def _OpenTestFile(self, path_segments):
        """Opens a test file.

        Args:
          path_segments (list[str]): path segments of the test file.

        Returns:
          FileIO: file-like object of the test file.
        """
        test_path = self._GetTestFilePath(path_segments)
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        return resolver.Resolver.OpenFileObject(test_os_path_spec)

    def testOpenClose(self):
        """Test the Open and Close functions."""
        file_object = self._OpenTestFile(["syslog.sgz"])

        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            self.assertEqual(test_file.block_size, 1024)
            self.assertEqual(test_file.media_size, 1247)
            self.assertEqual(test_file.number_of_blocks, 3)
            self.assertEqual(test_file.get_size(), 1247)

        finally:
            test_file.close()

        with self.assertRaises(OSError):
            test_file.get_size()

        # Test opening a file that is not a SGZIP image.
        file_object = self._OpenTestFile(["syslog.gz"])

        test_file = sgzipfile.SGZIPImageFile()

        with self.assertRaises(OSError):
            test_file.Open(file_object)

    def testOpenAfterError(self):
        """Test the Open function after an error and on an opened file."""
        first_block = zlib.compress(b"A" * 16)
        last_block = zlib.compress(b"B" * 4)

        test_file = sgzipfile.SGZIPImageFile()

        # Test with corrupt compressed data in the last block.
        with self.assertRaises(OSError):
            test_file.Open(self._CreateFileObject([first_block, b"\xff" * 8]))

        self.assertIsNone(test_file.block_size)
        self.assertEqual(test_file.media_size, 0)
        self.assertEqual(test_file.number_of_blocks, 0)

        with self.assertRaises(OSError):
            test_file.get_size()

        for _ in range(2):
            test_file.Open(self._CreateFileObject([first_block, last_block]))

            self.assertEqual(test_file.get_offset(), 0)
            self.assertEqual(test_file.number_of_blocks, 2)
            self.assertEqual(test_file.read(), b"A" * 16 + b"B" * 4)

        test_file.close()

        self.assertIsNone(test_file.block_size)
        self.assertEqual(test_file.media_size, 0)
        self.assertEqual(test_file.number_of_blocks, 0)

    def testOpenInvalidIndex(self):
        """Test the Open function with invalid index entries."""
        block = zlib.compress(b"A" * 16)

        for index in (
            # No index entries.
            [],
            # Index entry less than the previous index entry.
            [len(block), len(block) - 1],
            # Index entry out of bounds.
            [len(block), len(block) * 100],
        ):
            test_file = sgzipfile.SGZIPImageFile()

            with self.assertRaises(OSError):
                test_file.Open(self._CreateFileObject([block, block], index=index))

    def testReadInvalidBlock(self):
        """Test the read functionality with an invalid block."""
        first_block = zlib.compress(b"A" * 16)
        last_block = zlib.compress(b"C" * 4)

        for invalid_block, error_message in (
            # Block without the zlib checksum.
            (zlib.compress(b"B" * 16)[:-4], "Truncated compressed data"),
            (zlib.compress(b"B" * 17), "exceeds block size"),
            (zlib.compress(b"B" * 1024 * 1024), "exceeds block size"),
            (zlib.compress(b"B" * 8), "less than block size"),
            (zlib.compress(b""), "less than block size"),
        ):
            file_object = self._CreateFileObject(
                [first_block, invalid_block, last_block, zlib.compress(b"")]
            )
            test_file = sgzipfile.SGZIPImageFile()
            test_file.Open(file_object)

            try:
                self.assertEqual(test_file.get_size(), 36)
                self.assertEqual(test_file.read(16), b"A" * 16)

                with self.assertRaisesRegex(OSError, error_message):
                    test_file.read()

            finally:
                test_file.close()

    def testSeek(self):
        """Test the seek functionality."""
        file_object = self._OpenTestFile(["syslog.sgz"])

        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            test_file.seek(177)
            self.assertEqual(test_file.read(5), b"53:01")

            self.assertEqual(test_file.get_offset(), 182)

            test_file.seek(-10, os.SEEK_END)
            self.assertEqual(test_file.read(5), b"times")

            test_file.seek(2, os.SEEK_CUR)
            self.assertEqual(test_file.read(2), b"--")

            # Conforming to the POSIX seek the offset can exceed the file size
            # but reading will result in no data being returned.
            test_file.seek(2000, os.SEEK_SET)
            self.assertEqual(test_file.get_offset(), 2000)
            self.assertEqual(test_file.read(2), b"")

            # Test with an invalid offset.
            with self.assertRaises(OSError):
                test_file.seek(-10, os.SEEK_SET)

            # On error the offset should not change.
            self.assertEqual(test_file.get_offset(), 2000)

            # Test with an invalid whence.
            with self.assertRaises(OSError):
                test_file.seek(10, 5)

            # On error the offset should not change.
            self.assertEqual(test_file.get_offset(), 2000)

        finally:
            test_file.close()

    def testRead(self):
        """Test the read functionality."""
        file_object = self._OpenTestFile(["syslog.sgz"])

        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            test_file.seek(167, os.SEEK_SET)

            self.assertEqual(test_file.get_offset(), 167)

            expected_data = (
                b"Jan 22 07:53:01 myhostname.myhost.com CRON[31051]: (root) CMD "
                b"(touch /var/run/crond.somecheck)\n"
            )

            data = test_file.read(95)
            self.assertEqual(data, expected_data)

            self.assertEqual(test_file.get_offset(), 262)

            # Read across a block boundary.
            test_file.seek(1018, os.SEEK_SET)
            self.assertEqual(test_file.read(12), b"ron[1234]: A")

            # Read with a size greater than the file size.
            test_file.seek(0, os.SEEK_SET)
            data = test_file.read(1247 + 4)
            self.assertEqual(len(data), 1247)
            self.assertEqual(data[-10:], b"times ---\n")

            # Read all remaining data.
            test_file.seek(1237, os.SEEK_SET)
            self.assertEqual(test_file.read(), b"times ---\n")

        finally:
            test_file.close()


if __name__ == "__main__":
    unittest.main()
