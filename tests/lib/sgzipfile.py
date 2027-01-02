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


class ReadSizeFakeFile(fake_file_io.FakeFile):
    """Fake file-like object that keeps track of the reads for testing.

    Attributes:
      largest_read_size (int): largest number of bytes read at once.
      number_of_reads (int): number of times data was read.
    """

    def __init__(self, resolver_context, path_spec, file_data):
        """Initializes a file-like object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
          file_data (bytes): fake file data.
        """
        super().__init__(resolver_context, path_spec, file_data)
        self.largest_read_size = 0
        self.number_of_reads = 0

    def read(self, size=None):
        """Reads a byte string from the file-like object at the current offset.

        Args:
          size (Optional[int]): number of bytes to read, where None is all
              remaining data.

        Returns:
          bytes: data read.
        """
        data = super().read(size)
        self.largest_read_size = max(self.largest_read_size, len(data))
        self.number_of_reads += 1
        return data


class UnknownSizeFakeFile(fake_file_io.FakeFile):
    """Fake file-like object of which the size is not available for testing."""

    # pylint: disable=redundant-returns-doc

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: None since the size is not available.
        """
        return None


class SGZIPImageFileTest(shared_test_lib.BaseTestCase):
    """Tests a SGZIP storage media image file-like object."""

    _BLOCK_SIZE = 16

    def _CreateFileObject(
        self,
        compressed_blocks,
        file_object_class=fake_file_io.FakeFile,
        index=None,
        block_size=_BLOCK_SIZE,
        compression_method=b"gzip",
        index_signature=b"sgzidx",
    ):
        """Creates a file-like object of a SGZIP image.

        Args:
          compressed_blocks (list[bytes]): zlib compressed data of the blocks.
          file_object_class (Optional[type]): class of the file-like object.
          index (Optional[list[int]]): index entries, where None indicates
              the index entries should be determined from the blocks.
          block_size (Optional[int]): block size in the file header.
          compression_method (Optional[bytes]): compression method in the file
              header.
          index_signature (Optional[bytes]): signature in the index footer.

        Returns:
          FakeFile: file-like object of the SGZIP image.
        """
        data_segments = [b"sgz", struct.pack("<I", block_size), compression_method]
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
        data_segments.extend([struct.pack("<I", len(index)), index_signature])

        file_object = file_object_class(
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

    def testOpenEmptyBlocks(self):
        """Test the Open function with empty blocks at the end of the file."""
        block = zlib.compress(b"A" * 16)
        empty_block = zlib.compress(b"")

        for compressed_blocks, expected_data in (
            ([empty_block], b""),
            ([block], b"A" * 16),
            ([block, empty_block], b"A" * 16),
        ):
            with self.subTest(number_of_blocks=len(compressed_blocks)):
                test_file = sgzipfile.SGZIPImageFile()
                test_file.Open(self._CreateFileObject(compressed_blocks))

                try:
                    self.assertEqual(test_file.get_size(), len(expected_data))
                    self.assertEqual(test_file.read(), expected_data)

                finally:
                    test_file.close()

        for compressed_blocks in (
            [empty_block] * 2,
            [block] + [empty_block] * 2,
            [block] + [empty_block] * 1000,
        ):
            with self.subTest(number_of_blocks=len(compressed_blocks)):
                file_object = self._CreateFileObject(
                    compressed_blocks, file_object_class=ReadSizeFakeFile
                )
                test_file = sgzipfile.SGZIPImageFile()

                with self.assertRaisesRegex(OSError, "multiple empty blocks"):
                    test_file.Open(file_object)

                self.assertIsNone(test_file.block_size)
                self.assertEqual(test_file.number_of_blocks, 0)

                # Only the last 2 blocks should be read.
                self.assertLess(file_object.number_of_reads, 16)

    def testOpenInvalidHeaderOrFooter(self):
        """Test the Open function with an invalid file header or index footer."""
        block = zlib.compress(b"A" * 16)

        for arguments, error_message in (
            ({"block_size": 0}, "Unsupported block size: 0"),
            ({"block_size": 16 * 1024 * 1024 + 1}, "Unsupported block size: 16777217"),
            ({"compression_method": b"lzma"}, "Unsupported compression method"),
            ({"index_signature": b"sgzidy"}, "Unsupported index signature"),
        ):
            test_file = sgzipfile.SGZIPImageFile()

            with self.assertRaisesRegex(OSError, error_message):
                test_file.Open(self._CreateFileObject([block], **arguments))

            self.assertIsNone(test_file.block_size)

        # Test with a file that only contains a file header.
        file_object = fake_file_io.FakeFile(
            context.Context(),
            fake_path_spec.FakePathSpec(location="/image.sgz"),
            self._CreateFileObject([block]).read(11),
        )
        file_object.Open()

        test_file = sgzipfile.SGZIPImageFile()

        with self.assertRaisesRegex(OSError, "File too small to contain an index"):
            test_file.Open(file_object)

    def testOpenMaximumBlockSize(self):
        """Test the Open function with the maximum supported block size."""
        file_object = self._CreateFileObject(
            [zlib.compress(b"A" * 16)], block_size=16 * 1024 * 1024
        )
        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            self.assertEqual(test_file.block_size, 16 * 1024 * 1024)
            self.assertEqual(test_file.read(), b"A" * 16)

        finally:
            test_file.close()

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

    def testOpenLargeIndex(self):
        """Test the Open and read functions do not read the entire index at once."""
        blocks = [zlib.compress(b"A" * 16), zlib.compress(b"B" * 16)] * 500
        file_object = self._CreateFileObject(blocks, file_object_class=ReadSizeFakeFile)

        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            self.assertEqual(test_file.number_of_blocks, 1000)
            self.assertEqual(test_file.read(), (b"A" * 16 + b"B" * 16) * 500)

            test_file.seek(16 * 501)
            self.assertEqual(test_file.read(17), b"B" * 16 + b"A")

        finally:
            test_file.close()

        self.assertLess(file_object.largest_read_size, 64)

    def testOpenUnknownSize(self):
        """Test the Open function with a file of which the size is not available."""
        file_object = self._CreateFileObject(
            [zlib.compress(b"A" * 16)], file_object_class=UnknownSizeFakeFile
        )
        test_file = sgzipfile.SGZIPImageFile()

        with self.assertRaisesRegex(OSError, "Unable to determine file size"):
            test_file.Open(file_object)

        self.assertIsNone(test_file.block_size)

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

    def testReadInvalidIndex(self):
        """Test the read functionality with an invalid index entry."""
        block = zlib.compress(b"A" * 16)
        size = len(block)

        # The index entry of the second block is out of bounds.
        file_object = self._CreateFileObject(
            [block] * 4, index=[size, size * 100, size * 3, size * 4]
        )
        test_file = sgzipfile.SGZIPImageFile()
        test_file.Open(file_object)

        try:
            self.assertEqual(test_file.get_size(), 64)
            self.assertEqual(test_file.read(16), b"A" * 16)

            for offset in (16, 32):
                test_file.seek(offset)
                with self.assertRaisesRegex(OSError, "Invalid index entry"):
                    test_file.read(16)

            test_file.seek(48)
            self.assertEqual(test_file.read(16), b"A" * 16)

        finally:
            test_file.close()

        # Test with a compressed data size that is not supported.
        test_file = sgzipfile.SGZIPImageFile()
        setattr(test_file, "_MAXIMUM_COMPRESSED_DATA_SIZE", size - 1)

        with self.assertRaisesRegex(OSError, "Invalid index entry"):
            test_file.Open(self._CreateFileObject([block]))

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
            for size in (None, -1):
                test_file.seek(1237, os.SEEK_SET)
                self.assertEqual(test_file.read(size), b"times ---\n")

            # Read no data.
            test_file.seek(1237, os.SEEK_SET)
            self.assertEqual(test_file.read(0), b"")
            self.assertEqual(test_file.get_offset(), 1237)

        finally:
            test_file.close()


if __name__ == "__main__":
    unittest.main()
