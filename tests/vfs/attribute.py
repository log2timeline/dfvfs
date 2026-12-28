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
        """Reads bytes from the attribute, rejecting negative or >INT_MAX sizes."""
        if size is None:
            return self._stream.read()
        if size < 0 or size > 0x7FFFFFFF:
            raise ValueError("invalid read size value")
        return self._stream.read(size)

    def seek_offset(self, offset, whence=os.SEEK_SET):
        """Seeks within the attribute, raising OverflowError outside int64."""
        if offset >= (1 << 63) or offset < -(1 << 63):
            raise OverflowError("offset out of range")
        self._stream.seek(offset, whence)


class AttributeTest(shared_test_lib.BaseTestCase):
    """Tests the VFS attribute interface."""

    # pylint: disable=protected-access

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
            "user.test",
            b"hello world",
            extents=[(128, 11, 0x0), (256, 8, 0x2), (0, 4, 0x1)],
        )
        ext_attr = attribute.LibyalExtendedAttribute(native_attr)
        self.assertEqual(ext_attr.name, "user.test")
        self.assertEqual(ext_attr.get_size(), 11)
        self.assertTrue(ext_attr.seekable())
        self.assertEqual(ext_attr.read(0), b"")
        self.assertEqual(ext_attr.read(5), b"hello")
        self.assertEqual(ext_attr.get_offset(), 5)
        self.assertEqual(ext_attr.tell(), 5)
        ext_attr.seek(6, os.SEEK_SET)
        self.assertEqual(ext_attr.read(-1), b"world")
        ext_attr.seek(0, os.SEEK_SET)
        self.assertEqual(ext_attr.read(1 << 40), b"hello world")
        self.assertEqual(ext_attr.read(10), b"")
        with self.assertRaises(OSError):
            ext_attr.seek(1 << 64, os.SEEK_SET)

        # Chunked read clamps and restores original offset on mid-read failure.
        chunk_native = _FakeLibyalExtendedAttribute("user.chunk", b"abcdefghij")
        chunk_attr = attribute.LibyalExtendedAttribute(chunk_native)
        chunk_attr._MAXIMUM_READ_CHUNK_SIZE = 4
        self.assertEqual(chunk_attr.read(1 << 40), b"abcdefghij")

        chunk_attr.seek(2, os.SEEK_SET)
        calls = [0]
        original_read_buffer = chunk_native.read_buffer

        def _FailSecondChunk(size=None):
            calls[0] += 1
            if calls[0] == 2:
                raise OSError("chunk read failure")
            return original_read_buffer(size)

        chunk_native.read_buffer = _FailSecondChunk
        with self.assertRaises(OSError):
            chunk_attr.read(8)
        self.assertEqual(chunk_attr.get_offset(), 2)

        extents = ext_attr.GetExtents()
        self.assertEqual(len(extents), 3)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 128)
        self.assertEqual(extents[0].size, 11)
        self.assertEqual(extents[1].extent_type, definitions.EXTENT_TYPE_COMPRESSED)
        self.assertEqual(extents[2].extent_type, definitions.EXTENT_TYPE_SPARSE)

    def testStatAttribute(self):
        """Tests the StatAttribute class."""
        stat_attribute = attribute.StatAttribute()
        self.assertIsNone(stat_attribute.mode)
        self.assertEqual(stat_attribute.TYPE_FILE, definitions.FILE_ENTRY_TYPE_FILE)


if __name__ == "__main__":
    unittest.main()
