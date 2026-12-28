#!/usr/bin/env python3
"""Tests for the VFS extent."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.vfs import extent

from tests import test_lib as shared_test_lib


class ExtentTest(shared_test_lib.BaseTestCase):
    """Tests the VFS extent."""

    def testInitialize(self):
        """Test the __init__ function."""
        test_extent = extent.Extent(
            extent_type=definitions.EXTENT_TYPE_DATA, offset=1024, size=512
        )
        self.assertIsNotNone(test_extent)
        self.assertEqual(test_extent.extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(test_extent.offset, 1024)
        self.assertEqual(test_extent.size, 512)

    def testGetExtentsFromLibyalObject(self):
        """Tests the GetExtentsFromLibyalObject helper."""
        entries = [(0, 4096, 0x0), (4096, 8192, 0x1)]

        # Object exposing number_of_extents property.
        prop_object = types.SimpleNamespace(
            number_of_extents=2,
            get_extent=lambda index: entries[index],
        )
        extents = extent.GetExtentsFromLibyalObject(
            prop_object,
            allocated_extent_type=definitions.EXTENT_TYPE_DIRECTORY_ENTRIES,
        )
        self.assertEqual(len(extents), 2)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )
        self.assertEqual(extents[0].offset, 0)
        self.assertEqual(extents[0].size, 4096)
        self.assertEqual(extents[1].extent_type, definitions.EXTENT_TYPE_SPARSE)
        self.assertEqual(extents[1].offset, 4096)
        self.assertEqual(extents[1].size, 8192)

        # Object exposing get_number_of_extents() method.
        method_object = types.SimpleNamespace(
            get_number_of_extents=lambda: 1,
            get_extent=lambda index: entries[index],
        )
        extents = extent.GetExtentsFromLibyalObject(method_object)
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)

        # Inline extended attribute raising OSError returns [].
        def _RaiseOSError():
            """Raises OSError."""
            raise OSError("inline attribute has no extents")

        inline_object = types.SimpleNamespace(get_number_of_extents=_RaiseOSError)
        self.assertEqual(extent.GetExtentsFromLibyalObject(inline_object), [])


if __name__ == "__main__":
    unittest.main()
