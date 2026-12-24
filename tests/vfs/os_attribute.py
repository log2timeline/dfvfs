#!/usr/bin/env python3
"""Tests for the operating system attribute implementation."""

import os
import types
import unittest

from dfvfs.vfs import os_attribute

from tests import test_lib as shared_test_lib


class OSExtendedAttributeTest(shared_test_lib.BaseTestCase):
    """Tests for the OSExtendedAttribute class."""

    def testReadSeekAndProperties(self):
        """Tests read, seek, get_offset, tell, get_size, seekable, and name."""
        recorded_kwargs = []

        def _FakeGetXattr(_location, _name, **kwargs):
            """Returns fake extended attribute bytes and records kwargs."""
            recorded_kwargs.append(kwargs)
            return b"0123456789"

        fake_xattr = types.SimpleNamespace(getxattr=_FakeGetXattr)
        original_xattr = os_attribute.xattr
        os_attribute.xattr = fake_xattr
        try:
            attribute = os_attribute.OSExtendedAttribute("/tmp/file", "user.test")
            self.assertEqual(recorded_kwargs, [{"symlink": True}])
            self.assertEqual(attribute.name, "user.test")
            self.assertEqual(attribute.get_size(), 10)
            self.assertEqual(attribute.get_offset(), 0)
            self.assertEqual(attribute.tell(), 0)
            self.assertTrue(attribute.seekable())

            self.assertEqual(attribute.read(4), b"0123")
            self.assertEqual(attribute.get_offset(), 4)
            attribute.seek(2, os.SEEK_CUR)
            self.assertEqual(attribute.read(2), b"67")
            attribute.seek(-3, os.SEEK_END)
            self.assertEqual(attribute.read(), b"789")
            attribute.seek(0, os.SEEK_SET)
            self.assertEqual(attribute.read(), b"0123456789")
            self.assertEqual(attribute.read(), b"")
            attribute.seek(4, os.SEEK_SET)
            self.assertEqual(attribute.read(0), b"")
            self.assertEqual(attribute.read(-1), b"456789")

            with self.assertRaises(OSError):
                attribute.seek(0, 99)
            with self.assertRaises(OSError):
                attribute.seek(-1, os.SEEK_SET)
        finally:
            os_attribute.xattr = original_xattr


if __name__ == "__main__":
    unittest.main()
