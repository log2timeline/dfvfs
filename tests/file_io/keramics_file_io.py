#!/usr/bin/env python3
"""Tests for the Keramics file-like object."""

import os
import unittest

try:
    from pykeramics import vfs as pykeramics_vfs
except ImportError:
    pykeramics_vfs = None

from dfvfs.file_io import keramics_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class _FailDataStream:
    """Fake data stream raising RuntimeError."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, _size):
        """Raises RuntimeError."""
        raise RuntimeError("read fail")

    def seek(self, _offset, _whence):
        """Raises RuntimeError."""
        raise RuntimeError("seek fail")

    def get_offset(self):
        """Raises RuntimeError."""
        raise RuntimeError("offset fail")

    def get_size(self):
        """Raises RuntimeError."""
        raise RuntimeError("size fail")


@unittest.skipIf(pykeramics_vfs is None, "requires pykeramics")
class KeramicsFileTest(shared_test_lib.BaseTestCase):
    """Tests the file-like object implementation using pyfsext.file_entry."""

    # pylint: disable=protected-access

    def GetPathSpec(self, path):
        """Retrieves a path specification of the test file.

        Args:
          path (str): path of the test file within the test image.

        Returns:
          PathSpec: path specification of the test file.
        """
        image_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(image_path)

        os_location = pykeramics_vfs.VfsLocation.new_base_from_string(
            pykeramics_vfs.VfsType.OS, image_path
        )
        ext_location = os_location.new_with_layer_from_string(
            pykeramics_vfs.VfsType.EXT, path
        )
        return path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_KERAMICS, location=ext_location
        )

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = self.GetPathSpec("/passwords.txt")
        file_object = keramics_file_io.KeramicsFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 116)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        file_object = keramics_file_io.KeramicsFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 22)

        file_object.seek(10)
        self.assertEqual(file_object.read(5), b"other")
        self.assertEqual(file_object.get_offset(), 15)

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"her f")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"e.")

        # Conforming to the POSIX seek the offset can exceed the file size
        # but reading will result in no data being returned.
        file_object.seek(300, os.SEEK_SET)
        self.assertEqual(file_object.get_offset(), 300)
        self.assertEqual(file_object.read(2), b"")

        with self.assertRaises(IOError):
            file_object.seek(-10, os.SEEK_SET)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

        with self.assertRaises(IOError):
            file_object.seek(10, 5)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

    def testRead(self):
        """Test the read functionality."""
        path_spec = self.GetPathSpec("/passwords.txt")
        file_object = keramics_file_io.KeramicsFile(self._resolver_context, path_spec)

        file_object.Open()
        read_buffer = file_object.read()
        self.assertEqual(file_object.read(1 << 40), b"")
        file_object.seek(0, os.SEEK_SET)
        self.assertEqual(file_object.read(1 << 40), read_buffer)
        self.assertEqual(file_object.read(0), b"")

        expected_buffer = (
            b"place,user,password\n"
            b"bank,joesmith,superrich\n"
            b"alarm system,-,1234\n"
            b"treasure chest,-,1111\n"
            b"uber secret laire,admin,admin\n"
        )

        self.assertEqual(read_buffer, expected_buffer)

        # TODO: add boundary scenarios.

    def testEdgeCasesAndErrors(self):
        """Tests KeramicsFile error handling and closed-state operations."""
        valid_path_spec = self.GetPathSpec("/passwords.txt")
        closed_file = keramics_file_io.KeramicsFile(
            self._resolver_context, valid_path_spec
        )
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        missing_path_spec = self.GetPathSpec("/does_not_exist")
        with self.assertRaises(OSError):
            keramics_file_io.KeramicsFile(
                self._resolver_context, missing_path_spec
            ).Open()

        # Directory has no default data stream.
        directory_path_spec = self.GetPathSpec("/")
        with self.assertRaises(OSError):
            keramics_file_io.KeramicsFile(
                self._resolver_context, directory_path_spec
            ).Open()

        # RuntimeError from underlying data stream is converted to OSError, and
        # read(-1) reads all remaining bytes without raising.
        open_file = keramics_file_io.KeramicsFile(
            self._resolver_context, valid_path_spec
        )
        open_file.Open()
        try:
            open_file.seek(10, os.SEEK_SET)
            remaining = open_file.read(-1)
            self.assertEqual(len(remaining), open_file.get_size() - 10)

            open_file._keramics_data_stream = _FailDataStream()
            with self.assertRaises(OSError):
                open_file.read(1)
            with self.assertRaises(OSError):
                open_file.seek(0)
            with self.assertRaises(OSError):
                open_file.get_offset()
            with self.assertRaises(OSError):
                open_file.get_size()

            # OverflowError on extreme seek offset is converted to OSError.
            class _OverflowSeekStream(_FailDataStream):
                """Fake data stream raising OverflowError on seek."""

                def seek(self, _offset, _whence):
                    """Raises OverflowError."""
                    raise OverflowError("offset too large")

            open_file._keramics_data_stream = _OverflowSeekStream()
            with self.assertRaises(OSError):
                open_file.seek(2**64, os.SEEK_SET)
        finally:
            open_file.close()


if __name__ == "__main__":
    unittest.main()
