#!/usr/bin/env python3
"""Tests for the compressed stream file-like object."""

import bz2
import lzma
import os
import unittest
import zlib

from dfvfs.file_io import compressed_stream_io
from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context

from tests.file_io import test_lib


class BZIP2CompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a BZIP2 compressed stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.bz2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_BZIP2,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # Test SEEK_CUR after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(177, os.SEEK_CUR)
        self.assertEqual(file_object.read(5), b"53:01")

        # Test SEEK_END after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

        # Small initial read is lazy (does not force _GetStreamSize), and
        # calling get_size() mid-stream preserves subsequent reads.
        lazy_stream = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        lazy_stream.Open()
        first_chunk = lazy_stream.read(16)
        self.assertEqual(len(first_chunk), 16)
        self.assertIsNone(lazy_stream._stream_size)  # pylint: disable=protected-access
        stream_size = lazy_stream.get_size()
        self.assertGreater(stream_size, 16)
        second_chunk = lazy_stream.read(16)
        self.assertEqual(len(second_chunk), 16)
        lazy_stream.seek(0, os.SEEK_SET)
        self.assertEqual(lazy_stream.read(32), first_chunk + second_chunk)
        lazy_stream.close()


class BZIP2MultiStreamCompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a BZIP2 compressed stream with multiple streams."""

    # pylint: disable=protected-access

    def _OpenCompressedStream(self, buffer_size):
        """Opens the compressed stream.

        Args:
          buffer_size (int): size of the compressed data buffer.

        Returns:
          CompressedStream: compressed stream file-like object.
        """
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        setattr(file_object, "_COMPRESSED_DATA_BUFFER_SIZE", buffer_size)
        file_object.Open()

        return file_object

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog"])
        self._SkipIfPathNotExists(test_path)

        with open(test_path, "rb") as file_object:
            self._uncompressed_data = file_object.read()

        # Compress the data as multiple streams, similar to pbzip2.
        compressed_data = b"".join(
            [
                bz2.compress(self._uncompressed_data[:600]),
                bz2.compress(self._uncompressed_data[600:]),
            ]
        )

        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/syslog.bz2")
        self._fake_file_object = fake_file_io.FakeFile(
            self._resolver_context, test_fake_path_spec, compressed_data
        )
        self._fake_file_object.Open()
        self._resolver_context.CacheFileObject(
            test_fake_path_spec, self._fake_file_object
        )

        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_BZIP2,
            parent=test_fake_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._fake_file_object.close()
        self._resolver_context.Empty()

    def testRead(self):
        """Test the read functionality."""
        # The smaller sizes split the signature of the second stream.
        for buffer_size in (1, 2, 64, 64 * 1024):
            file_object = self._OpenCompressedStream(buffer_size)

            try:
                self._TestGetSizeFileObject(file_object)
                self._TestReadFileObject(file_object)

                file_object.seek(0, os.SEEK_SET)
                self.assertEqual(file_object.read(), self._uncompressed_data)

            finally:
                file_object.close()

    def testReadCorruptStream(self):
        """Test the read functionality with a corrupt second stream."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/corrupt.bz2")
        fake_file_object = fake_file_io.FakeFile(
            self._resolver_context,
            test_fake_path_spec,
            b"".join([bz2.compress(b"This is a test."), b"BZh9corrupt"]),
        )
        fake_file_object.Open()
        self._resolver_context.CacheFileObject(test_fake_path_spec, fake_file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_BZIP2,
            parent=test_fake_path_spec,
        )
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, path_spec
        )
        file_object.Open()

        try:
            with self.assertRaises(errors.BackEndError):
                file_object.read()

        finally:
            file_object.close()
            fake_file_object.close()

    def testSeek(self):
        """Test the seek functionality."""
        file_object = self._OpenCompressedStream(64)

        try:
            self._TestSeekFileObject(file_object)

            # Seek to before, at and after the start of the second stream.
            for offset in (610, 595, 600):
                file_object.seek(offset, os.SEEK_SET)
                self.assertEqual(
                    file_object.read(10), self._uncompressed_data[offset : offset + 10]
                )

        finally:
            file_object.close()


class DeflateCompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a DEFLATE compressed stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog"])
        self._SkipIfPathNotExists(test_path)

        with open(test_path, "rb") as file_object:
            uncompressed_data = file_object.read()

        # Raw DEFLATE compressed data without a zlib header and footer.
        compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        compressed_data = b"".join(
            [compressor.compress(uncompressed_data), compressor.flush()]
        )

        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/syslog.deflate")
        self._fake_file_object = fake_file_io.FakeFile(
            self._resolver_context, test_fake_path_spec, compressed_data
        )
        self._fake_file_object.Open()
        self._resolver_context.CacheFileObject(
            test_fake_path_spec, self._fake_file_object
        )

        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_DEFLATE,
            parent=test_fake_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._fake_file_object.close()
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # Test SEEK_CUR after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(177, os.SEEK_CUR)
        self.assertEqual(file_object.read(5), b"53:01")

        # Test SEEK_END after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

        # Small initial read is lazy (does not force _GetStreamSize), and
        # calling get_size() mid-stream preserves subsequent reads.
        lazy_stream = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        lazy_stream.Open()
        first_chunk = lazy_stream.read(16)
        self.assertEqual(len(first_chunk), 16)
        self.assertIsNone(lazy_stream._stream_size)  # pylint: disable=protected-access
        stream_size = lazy_stream.get_size()
        self.assertGreater(stream_size, 16)
        second_chunk = lazy_stream.read(16)
        self.assertEqual(len(second_chunk), 16)
        lazy_stream.seek(0, os.SEEK_SET)
        self.assertEqual(lazy_stream.read(32), first_chunk + second_chunk)
        lazy_stream.close()


class LZMACompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a LZMA compressed stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.lzma"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_LZMA,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # Test SEEK_CUR after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(177, os.SEEK_CUR)
        self.assertEqual(file_object.read(5), b"53:01")

        # Test SEEK_END after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

        # Small initial read is lazy (does not force _GetStreamSize), and
        # calling get_size() mid-stream preserves subsequent reads.
        lazy_stream = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        lazy_stream.Open()
        first_chunk = lazy_stream.read(16)
        self.assertEqual(len(first_chunk), 16)
        self.assertIsNone(lazy_stream._stream_size)  # pylint: disable=protected-access
        stream_size = lazy_stream.get_size()
        self.assertGreater(stream_size, 16)
        second_chunk = lazy_stream.read(16)
        self.assertEqual(len(second_chunk), 16)
        lazy_stream.seek(0, os.SEEK_SET)
        self.assertEqual(lazy_stream.read(32), first_chunk + second_chunk)
        lazy_stream.close()


class XZCompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a XZ compressed stream file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.xz"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_XZ,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # Test SEEK_CUR after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(177, os.SEEK_CUR)
        self.assertEqual(file_object.read(5), b"53:01")

        # Test SEEK_END after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

        # Small initial read is lazy (does not force _GetStreamSize), and
        # calling get_size() mid-stream preserves subsequent reads.
        lazy_stream = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        lazy_stream.Open()
        first_chunk = lazy_stream.read(16)
        self.assertEqual(len(first_chunk), 16)
        self.assertIsNone(lazy_stream._stream_size)  # pylint: disable=protected-access
        stream_size = lazy_stream.get_size()
        self.assertGreater(stream_size, 16)
        second_chunk = lazy_stream.read(16)
        self.assertEqual(len(second_chunk), 16)
        lazy_stream.seek(0, os.SEEK_SET)
        self.assertEqual(lazy_stream.read(32), first_chunk + second_chunk)
        lazy_stream.close()


class ZlibCompressedStreamTest(test_lib.SyslogTestCase):
    """The unit test for a zlib compressed stream file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.zlib"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._compressed_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_ZLIB,
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # Test SEEK_CUR after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(177, os.SEEK_CUR)
        self.assertEqual(file_object.read(5), b"53:01")

        # Test SEEK_END after open.
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

        # Small initial read is lazy (does not force _GetStreamSize), and
        # calling get_size() mid-stream preserves subsequent reads.
        lazy_stream = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        lazy_stream.Open()
        first_chunk = lazy_stream.read(16)
        self.assertEqual(len(first_chunk), 16)
        self.assertIsNone(lazy_stream._stream_size)  # pylint: disable=protected-access
        stream_size = lazy_stream.get_size()
        self.assertGreater(stream_size, 16)
        second_chunk = lazy_stream.read(16)
        self.assertEqual(len(second_chunk), 16)
        lazy_stream.seek(0, os.SEEK_SET)
        self.assertEqual(lazy_stream.read(32), first_chunk + second_chunk)
        lazy_stream.close()

    def testReadInParts(self):
        """Test reading the stream in parts."""
        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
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

    def testSmallBufferAndErrors(self):
        """Tests multi-buffer reading, realignment, and error handling."""
        # Missing parent path spec.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_ZLIB,
            parent=self._compressed_stream_path_spec.parent,
        )
        test_path_spec.parent = None
        test_file = compressed_stream_io.CompressedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        # Missing compression_method attribute.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_ZLIB,
            parent=self._compressed_stream_path_spec.parent,
        )
        test_path_spec.compression_method = None
        test_file = compressed_stream_io.CompressedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        file_object = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        with self.assertRaises(OSError):
            file_object.read(1)
        with self.assertRaises(OSError):
            file_object.seek(0)
        with self.assertRaises(OSError):
            file_object.get_offset()
        with self.assertRaises(OSError):
            file_object.get_size()

        setattr(file_object, "_COMPRESSED_DATA_BUFFER_SIZE", 64)
        file_object.Open()
        try:
            expected_data = file_object.read()
            self.assertEqual(len(expected_data), 1247)
            self.assertEqual(len(expected_data), file_object.get_size())

            # Seek to middle, read across multiple buffers, then seek backwards.
            file_object.seek(200, os.SEEK_SET)
            self.assertEqual(file_object.read(400), expected_data[200:600])

            file_object.seek(50, os.SEEK_SET)
            self.assertEqual(file_object.read(20), expected_data[50:70])

            # Forward seek within current buffer, then read straddling buffer end.
            file_object.seek(80, os.SEEK_SET)
            self.assertEqual(file_object.read(100), expected_data[80:180])

            # Forward seek beyond current buffer.
            file_object.seek(900, os.SEEK_SET)
            self.assertEqual(file_object.read(200), expected_data[900:1100])

            # Seek past EOF and read returns empty bytes.
            file_object.seek(file_object.get_size() + 5, os.SEEK_SET)
            self.assertEqual(file_object.read(10), b"")

            # Invalid negative _current_offset and negative stream size error paths.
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

        # Test unknown compression method raises PathSpecError on Open().
        unknown_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method="unknown_compression",
            parent=self._compressed_stream_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            compressed_stream_io.CompressedStream(
                self._resolver_context, unknown_path_spec
            ).Open()

        # Test bounded decompression (small max_length) and negative read(-1).
        bounded_file = compressed_stream_io.CompressedStream(
            self._resolver_context, self._compressed_stream_path_spec
        )
        setattr(bounded_file, "_MAXIMUM_UNCOMPRESSED_DATA_SIZE", 128)
        bounded_file.Open()
        try:
            all_data = bounded_file.read(-1)
            self.assertEqual(len(all_data), 1247)
        finally:
            bounded_file.close()

        # Raw DEFLATE stream crossing max_length must not truncate output.
        raw_payload = b"A" * 200
        compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        raw_deflate_data = compressor.compress(raw_payload) + compressor.flush()
        deflate_context = context.Context()
        parent_fake_spec = fake_path_spec.FakePathSpec(location="/raw.deflate")
        parent_fake_file = fake_file_io.FakeFile(
            deflate_context, parent_fake_spec, raw_deflate_data
        )
        parent_fake_file.Open()
        deflate_context.CacheFileObject(parent_fake_spec, parent_fake_file)
        deflate_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
            compression_method=definitions.COMPRESSION_METHOD_DEFLATE,
            parent=parent_fake_spec,
        )
        deflate_file = compressed_stream_io.CompressedStream(
            deflate_context, deflate_path_spec
        )
        setattr(deflate_file, "_MAXIMUM_UNCOMPRESSED_DATA_SIZE", 128)
        deflate_file.Open()
        try:
            self.assertEqual(deflate_file.read(), raw_payload)
            self.assertEqual(deflate_file.get_size(), len(raw_payload))
        finally:
            deflate_file.close()
            deflate_context.Empty()

        # Concatenated multi-stream BZIP2 and XZ files decompress all streams,
        # including XZ null padding starting at or split across buffer boundaries.
        multi_payload = b"first stream|" + b"second stream!"
        multi_bz2 = bz2.compress(b"first stream|") + bz2.compress(b"second stream!")
        xz_part_1 = lzma.compress(b"first stream|")
        multi_xz = xz_part_1 + b"\x00\x00\x00\x00" + lzma.compress(b"second stream!")
        for method, compressed_bytes, location, buffer_size in (
            (definitions.COMPRESSION_METHOD_BZIP2, multi_bz2, "/multi.bz2", None),
            ("BZIP2", multi_bz2, "/multi_upper.bz2", None),
            (definitions.COMPRESSION_METHOD_XZ, multi_xz, "/multi.xz", None),
            ("XZ", multi_xz, "/multi_upper.xz", None),
            (
                definitions.COMPRESSION_METHOD_XZ,
                multi_xz,
                "/multi_boundary.xz",
                len(xz_part_1),
            ),
            (
                definitions.COMPRESSION_METHOD_XZ,
                multi_xz,
                "/multi_split_pad.xz",
                len(xz_part_1) + 2,
            ),
        ):
            multi_context = context.Context()
            parent_spec = fake_path_spec.FakePathSpec(location=location)
            parent_file = fake_file_io.FakeFile(
                multi_context, parent_spec, compressed_bytes
            )
            parent_file.Open()
            multi_context.CacheFileObject(parent_spec, parent_file)
            stream_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
                compression_method=method,
                parent=parent_spec,
            )
            multi_stream = compressed_stream_io.CompressedStream(
                multi_context, stream_spec
            )
            if buffer_size is not None:
                setattr(multi_stream, "_COMPRESSED_DATA_BUFFER_SIZE", buffer_size)
            multi_stream.Open()
            try:
                self.assertEqual(multi_stream.read(), multi_payload)
                self.assertEqual(multi_stream.get_size(), len(multi_payload))
            finally:
                multi_stream.close()
                multi_context.Empty()

        # CompressedStream enforces _MAXIMUM_STREAM_SIZE to block zip/xz bombs.
        bomb_context = context.Context()
        bomb_parent_spec = fake_path_spec.FakePathSpec(location="/bomb.xz")
        bomb_parent_file = fake_file_io.FakeFile(
            bomb_context, bomb_parent_spec, lzma.compress(b"\x00" * 4096)
        )
        bomb_parent_file.Open()
        bomb_context.CacheFileObject(bomb_parent_spec, bomb_parent_file)
        bomb_stream = compressed_stream_io.CompressedStream(
            bomb_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
                compression_method=definitions.COMPRESSION_METHOD_XZ,
                parent=bomb_parent_spec,
            ),
        )
        setattr(bomb_stream, "_MAXIMUM_STREAM_SIZE", 1024)
        bomb_stream.Open()
        try:
            with self.assertRaises(OSError):
                bomb_stream.get_size()
            with self.assertRaises(OSError):
                bomb_stream.read()
        finally:
            bomb_stream.close()
            bomb_context.Empty()

        # Multi-chunk bomb failure resets stream alignment so retry read/get_size
        # still raise OSError instead of AttributeError or fake EOF.
        retry_context = context.Context()
        retry_parent_spec = fake_path_spec.FakePathSpec(location="/retry_bomb.xz")
        retry_parent_file = fake_file_io.FakeFile(
            retry_context, retry_parent_spec, lzma.compress(b"A" * 2048)
        )
        retry_parent_file.Open()
        retry_context.CacheFileObject(retry_parent_spec, retry_parent_file)
        retry_stream = compressed_stream_io.CompressedStream(
            retry_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
                compression_method=definitions.COMPRESSION_METHOD_XZ,
                parent=retry_parent_spec,
            ),
        )
        setattr(retry_stream, "_MAXIMUM_UNCOMPRESSED_DATA_SIZE", 512)
        setattr(retry_stream, "_MAXIMUM_STREAM_SIZE", 1024)
        retry_stream.Open()
        try:
            self.assertEqual(retry_stream.read(1), b"A")
            with self.assertRaises(OSError):
                retry_stream.read()
            # Failed read preserves current offset instead of advancing past
            # discarded chunks, and subsequent full read / get_size still fail.
            self.assertEqual(retry_stream.get_offset(), 1)
            self.assertEqual(retry_stream.read(1), b"A")
            with self.assertRaises(OSError):
                retry_stream.read()
            with self.assertRaises(OSError):
                retry_stream.get_size()
        finally:
            retry_stream.close()
            retry_context.Empty()

        # Mid-stream corrupt chunk raises BackEndError, preserves offset, and
        # retrying read() still raises BackEndError instead of fake EOF.
        corrupt_context = context.Context()
        compressor = zlib.compressobj()
        chunk1_compressed = compressor.compress(b"B" * 2048) + compressor.flush(
            zlib.Z_SYNC_FLUSH
        )
        corrupt_payload = chunk1_compressed + b"\xff" * 64
        corrupt_parent_spec = fake_path_spec.FakePathSpec(location="/corrupt.zlib")
        corrupt_parent_file = fake_file_io.FakeFile(
            corrupt_context, corrupt_parent_spec, corrupt_payload
        )
        corrupt_parent_file.Open()
        corrupt_context.CacheFileObject(corrupt_parent_spec, corrupt_parent_file)
        corrupt_stream = compressed_stream_io.CompressedStream(
            corrupt_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_COMPRESSED_STREAM,
                compression_method=definitions.COMPRESSION_METHOD_ZLIB,
                parent=corrupt_parent_spec,
            ),
        )
        setattr(
            corrupt_stream,
            "_COMPRESSED_DATA_BUFFER_SIZE",
            len(chunk1_compressed),
        )
        corrupt_stream.Open()
        try:
            self.assertEqual(corrupt_stream.read(1), b"B")
            with self.assertRaises(errors.BackEndError):
                corrupt_stream.read()
            self.assertEqual(corrupt_stream.get_offset(), 1)
            with self.assertRaises(errors.BackEndError):
                corrupt_stream.read()
            self.assertIsNone(corrupt_stream._stream_size)
        finally:
            corrupt_stream.close()
            corrupt_context.Empty()


if __name__ == "__main__":
    unittest.main()
