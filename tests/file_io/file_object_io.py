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
            with self.assertRaises(OSError):
                file_object.seek(-1, os.SEEK_SET)
            with self.assertRaises(OSError):
                file_object.seek(0, 5)
        finally:
            file_object.close()

        # Calling close() when already closed is a no-op.
        file_object.close()

    def testChunkedReadAndUnknownSize(self):
        """Tests chunked reads above _MAXIMUM_READ_CHUNK_SIZE and None size."""
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/chunked")
        payload = b"0123456789abcdef"

        class _CappedChunkIO(_PlainBytesFileObjectIO):
            """FileObjectIO with a tiny read chunk size."""

            _MAXIMUM_READ_CHUNK_SIZE = 4

        chunked = _CappedChunkIO(resolver_context, path_spec, payload)
        chunked.Open()
        try:
            self.assertEqual(chunked.read(10), payload[:10])
            self.assertEqual(chunked.read(-1), payload[10:])
            chunked.seek(0, os.SEEK_SET)
            self.assertEqual(chunked.read(), payload)
        finally:
            chunked.close()

        class _NoneSizeFileObject:
            """File object whose get_size() returns None."""

            # pylint: disable=invalid-name

            def get_offset(self):
                """Returns current offset."""
                return 0

            def get_size(self):
                """Returns None."""
                return None

            def read(self, _size):
                """Returns empty bytes."""
                return b""

            def seek(self, _offset, _whence=0):
                """No-op seek."""

            def close(self):
                """No-op close."""

        class _NoneSizeIO(file_object_io.FileObjectIO):
            """FileObjectIO wrapping a backend with unknown size."""

            def _OpenFileObject(self, _path_spec):
                """Returns a backend returning None for get_size()."""
                return _NoneSizeFileObject()

        unknown_size_io = _NoneSizeIO(resolver_context, path_spec)
        unknown_size_io.Open()
        try:
            with self.assertRaises(OSError):
                unknown_size_io.read()
        finally:
            unknown_size_io.close()


if __name__ == "__main__":
    unittest.main()
