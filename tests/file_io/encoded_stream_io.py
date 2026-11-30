#!/usr/bin/env python3
"""Tests for the encoded stream file-like object."""

import os
import unittest

from dfvfs.file_io import encoded_stream_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class Base16EncodedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a base16 encoded stream file-like object."""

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

        file_object.seek(0, os.SEEK_SET)
        self.assertEqual(file_object.read(0), b"")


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

    def testReadWithSmallBuffer(self):
        """Test reading across many encoded data buffer boundaries."""
        test_path = self._GetTestFilePath(["syslog"])
        self._SkipIfPathNotExists(test_path)

        with open(test_path, "rb") as file_object:
            expected_data = file_object.read()

        # Note that the buffer sizes are chosen to split groups of 4 base64
        # characters and line breaks over multiple buffers.
        for buffer_size in (3, 16, 77):
            file_object = encoded_stream_io.EncodedStream(
                self._resolver_context, self._encoded_stream_path_spec
            )
            # Note that setattr is used since the attribute is a class constant.
            setattr(file_object, "_ENCODED_DATA_BUFFER_SIZE", buffer_size)
            file_object.Open()

            self.assertEqual(file_object.get_size(), len(expected_data))
            self.assertEqual(file_object.read(), expected_data)

            file_object.seek(0, os.SEEK_SET)
            data_parts = []
            data = file_object.read(100)
            while data:
                data_parts.append(data)
                data = file_object.read(100)

            self.assertEqual(b"".join(data_parts), expected_data)

            # Seek while part of a group of 4 base64 characters is pending.
            file_object.seek(0, os.SEEK_SET)
            self.assertEqual(file_object.read(100), expected_data[:100])

            file_object.seek(7, os.SEEK_SET)
            self.assertEqual(file_object.read(700), expected_data[7:707])

    def testReadWithIncompleteData(self):
        """Test reading a stream with incomplete encoded data at the end."""
        test_path = self._GetTestFilePath(["syslog.base64"])
        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        # Note that the data range skips the first line of 77 bytes and removes
        # the trailing "=\n" of the last group of 4 base64 characters.
        test_data_range_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            range_offset=77,
            range_size=1607,
            parent=test_os_path_spec,
        )
        encoded_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCODED_STREAM,
            encoding_method=definitions.ENCODING_METHOD_BASE64,
            parent=test_data_range_path_spec,
        )
        file_object = encoded_stream_io.EncodedStream(
            self._resolver_context, encoded_stream_path_spec
        )
        file_object.Open()

        with self.assertRaises(errors.BackEndError):
            file_object.get_size()


if __name__ == "__main__":
    unittest.main()
