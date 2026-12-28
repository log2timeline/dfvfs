#!/usr/bin/env python3
"""Tests for the Keramics attribute."""

import os
import types
import unittest

try:
    from pykeramics import vfs as pykeramics_vfs
except ImportError:
    pykeramics_vfs = None

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

try:
    from dfvfs.vfs import keramics_attribute
    from dfvfs.vfs import keramics_file_system
except ImportError:
    pykeramics_vfs = None

from tests import test_lib as shared_test_lib


@unittest.skipIf(pykeramics_vfs is None, "requires pykeramics")
class KeramicsExtendedAttributeTest(shared_test_lib.BaseTestCase):
    """Tests the Keramics extended attribute."""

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
        self._resolver_context = context.Context()

        path_spec = self.GetPathSpec("/")
        self._file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        path_spec = self.GetPathSpec("/a_directory/a_file")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        pykeramics_extended_attribute = (
            file_entry._keramics_file_entry.get_extended_attribute_by_index(0)
        )
        self.assertIsNotNone(pykeramics_extended_attribute)
        self.assertEqual(pykeramics_extended_attribute.name.to_string(), "user.myxattr")

        test_attribute = keramics_attribute.KeramicsExtendedAttribute(
            pykeramics_extended_attribute
        )
        self.assertIsNotNone(test_attribute)

        with self.assertRaises(errors.BackEndError):
            keramics_attribute.KeramicsExtendedAttribute(None)

    def testReadSeekAndProperties(self):
        """Tests KeramicsExtendedAttribute read, seek, extents, and properties."""
        # Exercise real attribute + synthetic error/delegation paths.
        path_spec = self.GetPathSpec("/a_directory/a_file")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        raw_attribute = file_entry._keramics_file_entry.get_extended_attribute_by_index(
            0
        )
        test_attribute = keramics_attribute.KeramicsExtendedAttribute(raw_attribute)

        self.assertEqual(test_attribute.name, "user.myxattr")
        self.assertEqual(test_attribute.GetExtents(), [])
        self.assertTrue(test_attribute.seekable())
        size = test_attribute.get_size()
        self.assertGreater(size, 0)
        self.assertEqual(test_attribute.get_offset(), 0)
        self.assertEqual(test_attribute.tell(), 0)
        full_data = test_attribute.read()
        self.assertEqual(len(full_data), size)
        self.assertEqual(test_attribute.get_offset(), size)
        test_attribute.seek(0, os.SEEK_SET)
        self.assertEqual(test_attribute.get_offset(), 0)
        self.assertEqual(test_attribute.read(-1), full_data)

        # Synthetic attribute for error handling when data_stream raises RuntimeError.
        def _FailRead(_size):
            """Raises RuntimeError."""
            raise RuntimeError("read error")

        def _FailSeek(_offset, _whence):
            """Raises ValueError."""
            raise ValueError("seek error")

        seek_calls = []
        fake_data_stream = types.SimpleNamespace(
            get_offset=lambda: 2,
            get_size=lambda: 5,
            read=_FailRead,
            seek=lambda offset, whence: seek_calls.append((offset, whence)),
        )
        fake_attribute = types.SimpleNamespace(
            name=types.SimpleNamespace(to_string=lambda: "user.fake"),
            get_data_stream=lambda: fake_data_stream,
        )
        fake_test_attribute = keramics_attribute.KeramicsExtendedAttribute(
            fake_attribute
        )
        with self.assertRaises(OSError):
            fake_test_attribute.read()
        fake_test_attribute.seek(2, os.SEEK_SET)
        self.assertEqual(seek_calls, [(2, os.SEEK_SET)])
        self.assertEqual(fake_test_attribute.get_offset(), 2)
        self.assertEqual(fake_test_attribute.tell(), 2)
        self.assertEqual(fake_test_attribute.get_size(), 5)

        fake_data_stream.seek = _FailSeek
        with self.assertRaises(OSError):
            fake_test_attribute.seek(0, os.SEEK_SET)

        # OverflowError on seek and RuntimeError on get_offset/get_size wrap as OSError.
        with self.assertRaises(OSError):
            test_attribute.seek(1 << 64, os.SEEK_SET)

        def _FailRuntime():
            """Raises RuntimeError."""
            raise RuntimeError("backend error")

        fake_data_stream.get_offset = _FailRuntime
        fake_data_stream.get_size = _FailRuntime
        with self.assertRaises(OSError):
            fake_test_attribute.get_offset()
        with self.assertRaises(OSError):
            fake_test_attribute.get_size()


if __name__ == "__main__":
    unittest.main()
