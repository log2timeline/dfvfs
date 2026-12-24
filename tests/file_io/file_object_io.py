#!/usr/bin/env python3
"""Tests for the FileObjectIO and FileIO base classes."""

import io
import os
import unittest

from dfvfs.file_io import file_object_io
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class _PlainBytesFileObjectIO(file_object_io.FileObjectIO):
    """FileObjectIO wrapping a plain io.BytesIO without get_offset/get_size."""

    def __init__(self, resolver_context, path_spec, data):
        super().__init__(resolver_context, path_spec)
        self._data = data

    def _OpenFileObject(self, path_spec):
        """Returns a BytesIO or None when data is None."""
        if self._data is None:
            return None
        return io.BytesIO(self._data)


class FileObjectIOTest(shared_test_lib.BaseTestCase):
    """Tests for FileObjectIO and FileIO base methods."""

    def testClosedAndOpenOperations(self):
        """Tests FileObjectIO methods before open, when missing, and with tell/seek
        fallback."""
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/test")

        # _OpenFileObject returning None raises OSError.
        missing_file = _PlainBytesFileObjectIO(resolver_context, path_spec, None)
        with self.assertRaises(OSError):
            missing_file.Open()

        file_object = _PlainBytesFileObjectIO(resolver_context, path_spec, b"hello")

        # Operations before Open raise OSError.
        with self.assertRaises(OSError):
            file_object.read()
        with self.assertRaises(OSError):
            file_object.seek(0)
        with self.assertRaises(OSError):
            file_object.get_offset()
        with self.assertRaises(OSError):
            file_object.get_size()

        # Open, Open-twice error, tell() fallback, and seek-based get_size().
        file_object.Open()
        try:
            with self.assertRaises(OSError):
                file_object.Open()

            self.assertEqual(file_object.get_offset(), 0)
            self.assertEqual(file_object.tell(), 0)
            self.assertEqual(file_object.get_size(), 5)
            # Second get_size hits cached self._size.
            self.assertEqual(file_object.get_size(), 5)
            self.assertEqual(file_object.read(2), b"he")
            self.assertEqual(file_object.get_offset(), 2)
            file_object.seek(0, os.SEEK_SET)
            self.assertEqual(file_object.read(), b"hello")
        finally:
            file_object.close()

        # Calling close() when already closed is a no-op.
        file_object.close()


if __name__ == "__main__":
    unittest.main()
