#!/usr/bin/env python3
"""Tests for the VFS attribute interface."""

import io
import os
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.vfs import attribute

from tests import test_lib as shared_test_lib


class _FakeLibyalExtendedAttribute:
    """Fake libyal extended attribute object for testing."""

    # pylint: disable=invalid-name

    def __init__(self, name, data, extents=None):
        """Initializes a fake libyal extended attribute."""
        self.name = name
        self._stream = io.BytesIO(data)
        self._size = len(data)
        self._extents = extents or []

    @property
    def number_of_extents(self):
        """int: number of extents."""
        return len(self._extents)

    def get_extent(self, index):
        """Retrieves an extent tuple."""
        return self._extents[index]

    def get_offset(self):
        """Retrieves current offset."""
        return self._stream.tell()

    def get_size(self):
        """Retrieves size."""
        return self._size

    def read_buffer(self, size=None):
        """Reads bytes from the attribute."""
        if size is None:
            return self._stream.read()
        return self._stream.read(size)

    def seek_offset(self, offset, whence=os.SEEK_SET):
        """Seeks within the attribute."""
        self._stream.seek(offset, whence)


class AttributeTest(shared_test_lib.BaseTestCase):
    """Tests the VFS attribute interface."""

    def testTypeIndicator(self):
        """Tests the type_indicator property."""
        test_attribute = attribute.Attribute()
        self.assertIsNotNone(test_attribute)
        self.assertIsNone(test_attribute.type_indicator)

    def testLibyalExtendedAttribute(self):
        """Tests the LibyalExtendedAttribute wrapper."""
        with self.assertRaises(errors.BackEndError):
            attribute.LibyalExtendedAttribute(None)

        native_attr = _FakeLibyalExtendedAttribute(
            "user.test", b"hello world", extents=[(128, 11, 0x0)]
        )
        ext_attr = attribute.LibyalExtendedAttribute(native_attr)
        self.assertEqual(ext_attr.name, "user.test")
        self.assertEqual(ext_attr.get_size(), 11)
        self.assertTrue(ext_attr.seekable())
        self.assertEqual(ext_attr.read(5), b"hello")
        self.assertEqual(ext_attr.get_offset(), 5)
        self.assertEqual(ext_attr.tell(), 5)
        ext_attr.seek(6, os.SEEK_SET)
        self.assertEqual(ext_attr.read(), b"world")

        extents = ext_attr.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 128)
        self.assertEqual(extents[0].size, 11)

    def testStatAttribute(self):
        """Tests the StatAttribute class."""
        stat_attribute = attribute.StatAttribute()
        self.assertIsNone(stat_attribute.mode)
        self.assertEqual(stat_attribute.TYPE_FILE, definitions.FILE_ENTRY_TYPE_FILE)


if __name__ == "__main__":
    unittest.main()
