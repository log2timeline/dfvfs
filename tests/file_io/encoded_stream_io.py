#!/usr/bin/env python3
"""Tests for the encoded stream file-like object."""

import os
import unittest

from dfvfs.file_io import encoded_stream_io
from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context

from tests.file_io import test_lib


class Base16EncodedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a base16 encoded stream file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.base16"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encoded_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE16,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testReadWithSmallBuffer(self):
        """Test reading across many encoded data buffer boundaries."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        # Note that setattr is used since the attribute is a class constant.
        setattr(file_object, "_ENCODED_DATA_BUFFER_SIZE", 16)
        file_object.Open()

        expected_data = file_object.read()
        self.assertEqual(len(expected_data), file_object.get_size())

        file_object.seek(0, os.SEEK_SET)
        data_parts = []
        data = file_object.read(100)
        while data:
            data_parts.append(data)
            data = file_object.read(100)

        self.assertEqual(b"".join(data_parts), expected_data)

        file_object.seek(7, os.SEEK_SET)
        self.assertEqual(file_object.read(700), expected_data[7:707])

        # Read straddling a buffer boundary with size <= decoded buffer size.
        file_object.seek(5, os.SEEK_SET)
        self.assertEqual(file_object.read(6), expected_data[5:11])

        file_object.seek(0, os.SEEK_SET)
        self.assertEqual(file_object.read(0), b"")

    def testSetDecodedStreamSizeAndErrors(self):
        """Tests SetDecodedStreamSize and error handling."""
        # Missing parent path spec.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE16,
            parent=self._encoded_stream_path_spec.parent,
        )
        test_path_spec.parent = None
        test_file = encoded_stream_io.EncodedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        # Missing encoding_method attribute.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE16,
            parent=self._encoded_stream_path_spec.parent,
        )
        test_path_spec.encoding_method = None
        test_file = encoded_stream_io.EncodedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        # Unknown encoding_method raises PathSpecError on Open().
        unknown_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method="unknown_encoding",
            parent=self._encoded_stream_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            encoded_stream_io.EncodedStream(
                self._resolver_context, unknown_path_spec
            ).Open()

        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )

        with self.assertRaises(OSError):
            file_object.read(1)
        with self.assertRaises(OSError):
            file_object.seek(0)
        with self.assertRaises(OSError):
            file_object.get_offset()
        with self.assertRaises(OSError):
            file_object.get_size()

        with self.assertRaises(ValueError):
            file_object.SetDecodedStreamSize(-1)

        file_object.SetDecodedStreamSize(1247)
        file_object.Open()
        try:
            with self.assertRaises(OSError):
                file_object.SetDecodedStreamSize(100)

            file_object.seek(177, os.SEEK_CUR)
            self.assertEqual(file_object.read(5), b"53:01")

            file_object._current_offset = -1
            with self.assertRaises(OSError):
                file_object.read(1)
            with self.assertRaises(OSError):
                file_object.seek(0)
            file_object._current_offset = 0

            file_object._stream_size = -1
            with self.assertRaises(OSError):
                file_object.read(1)
        finally:
            file_object.close()


class Base32EncodedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a base32 encoded stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.base32"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encoded_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE32,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)


class Base64EncodedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a base64 encoded stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.base64"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encoded_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE64,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, self._encoded_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testRetryAfterCorruptEOFStillRaises(self):
        """Tests retrying read after a corrupt EOF error still raises."""
        resolver_context = context.Context()
        parent_spec = fake_path_spec.FakePathSpec(location="/corrupt.b64")
        parent_file = fake_file_io.FakeFile(resolver_context, parent_spec, b"AQIDB")
        parent_file.Open()
        resolver_context.CacheFileObject(parent_spec, parent_file)

        stream_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE64,
            parent=parent_spec,
        )
        stream = encoded_stream_io.EncodedStream(resolver_context, stream_spec)
        stream.Open()
        try:
            self.assertEqual(stream.read(3), b"\x01\x02\x03")
            with self.assertRaises(errors.BackEndError):
                stream.read(1)
            with self.assertRaises(errors.BackEndError):
                stream.read(1)
        finally:
            stream.close()
            resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
