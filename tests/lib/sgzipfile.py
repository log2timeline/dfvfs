#!/usr/bin/env python3
"""Tests for the Seekable GZIP (SGZIP) storage media image file."""

import os
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import sgzipfile
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class SGZIPImageFileTest(shared_test_lib.BaseTestCase):
    """Tests a SGZIP storage media image file-like object."""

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
