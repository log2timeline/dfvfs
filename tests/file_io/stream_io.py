#!/usr/bin/env python3
"""Tests for the sequential transform stream base file-like object."""

import os
import random
import unittest
import zlib

from dfvfs.file_io import fake_file_io
from dfvfs.file_io import stream_io
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class _FakeBufferedTransformer:
    """Transformer that drains buffered output to empty before needing input."""

    def __init__(self):
        """Initializes a fake buffered transformer."""
        super().__init__()
        self.eof = False
        self.needs_input = True
        self._pending_empty_drain = False

    def Transform(self, input_data, finalize=False):
        """Transforms input data, simulating a buffered empty drain on chunk 1.

        Args:
          input_data (bytes): input bytes.
          finalize (Optional[bool]): True if finalizing at EOF.

        Returns:
          tuple[bytes, bytes]: transformed output and remaining input bytes.
        """
        if self._pending_empty_drain:
            self._pending_empty_drain = False
            self.needs_input = True
            return b"", input_data

        if finalize:
            self.eof = True
            return input_data.upper(), b""

        if input_data:
            self._pending_empty_drain = True
            self.needs_input = False
            return input_data.upper(), b""

        return b"", b""


class _TestTransformStream(stream_io.TransformStream):
    """Concrete TransformStream backed by a FakeFile for testing."""

    def __init__(
        self,
        resolver_context,
        path_spec,
        parent_data,
        buffer_size=8,
        finalize_on_eof=False,
    ):
        """Initializes a test transform stream.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): path specification.
          parent_data (bytes): raw parent stream bytes.
          buffer_size (Optional[int]): input read buffer size.
          finalize_on_eof (Optional[bool]): True to finalize on EOF.
        """
        super().__init__(resolver_context, path_spec)
        self._buffer_size = buffer_size
        self._finalize_on_eof = finalize_on_eof
        self._parent_data = parent_data

    def _GetBufferSize(self):
        """Retrieves the input read buffer size."""
        return self._buffer_size

    def _GetTransformer(self):
        """Creates a fresh fake transformer."""
        return _FakeBufferedTransformer()

    def _HasBufferedTransformData(self):
        """Determines if the transformer has buffered output."""
        return (
            self._transformer is not None
            and not self._transformer.eof
            and not self._transformer.needs_input
        )

    def _IsTransformAtEnd(self):
        """Determines if the transformer has reached EOF."""
        return self._transformer is not None and self._transformer.eof

    def _Open(self):
        """Opens the backing fake file object."""
        self._file_object = fake_file_io.FakeFile(
            self._resolver_context, self._path_spec, self._parent_data
        )
        self._file_object.Open()

    def _ShouldFinalizeOnEOF(self):
        """Determines if finalization runs at EOF."""
        return self._finalize_on_eof

    def _TransformData(self, input_data, finalize=False):
        """Transforms a chunk of input bytes."""
        return self._transformer.Transform(input_data, finalize=finalize)


class _TestDeflateStream(stream_io.TransformStream):
    """Concrete TransformStream using raw zlib deflate decompression."""

    def __init__(self, resolver_context, path_spec, compressed_data, buffer_size=4096):
        """Initializes a test deflate stream.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): path specification.
          compressed_data (bytes): compressed bytes.
          buffer_size (Optional[int]): input read buffer size.
        """
        super().__init__(resolver_context, path_spec)
        self._buffer_size = buffer_size
        self._compressed_data = compressed_data

    def _GetBufferSize(self):
        """Retrieves the input read buffer size."""
        return self._buffer_size

    def _GetTransformer(self):
        """Creates a fresh zlib decompressor."""
        return zlib.decompressobj()

    def _HasBufferedTransformData(self):
        """Determines if zlib has buffered unconsumed input."""
        return (
            self._transformer is not None
            and not self._transformer.eof
            and bool(self._transformer.unconsumed_tail)
        )

    def _IsTransformAtEnd(self):
        """Determines if zlib reached EOF."""
        return self._transformer is not None and self._transformer.eof

    def _Open(self):
        """Opens the backing fake file object."""
        self._file_object = fake_file_io.FakeFile(
            self._resolver_context, self._path_spec, self._compressed_data
        )
        self._file_object.Open()

    def _TransformData(self, input_data, finalize=False):
        """Decompresses up to 8 KiB per call."""
        source = self._transformer.unconsumed_tail or input_data
        if finalize:
            return self._transformer.flush(), b""
        output = self._transformer.decompress(source, 8192)
        return output, b""


class TransformStreamTest(shared_test_lib.BaseTestCase):
    """Tests for TransformStream."""

    def testBufferedEmptyDrainDoesNotTruncate(self):
        """Tests that draining buffered data to empty falls through to read more."""
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/stream")
        payload = b"abcdefghijklmnopqrstuvwxyz0123456789"

        stream = _TestTransformStream(
            resolver_context, path_spec, payload, buffer_size=8, finalize_on_eof=True
        )

        # Unopened stream raises OSError on all IO operations.
        with self.assertRaises(OSError):
            stream.read()
        with self.assertRaises(OSError):
            stream.seek(0)
        with self.assertRaises(OSError):
            stream.get_offset()
        with self.assertRaises(OSError):
            stream.get_size()

        stream.Open()
        try:
            self.assertEqual(stream.read(), payload.upper())
            self.assertEqual(stream.get_size(), len(payload))
            self.assertEqual(stream.get_offset(), len(payload))

            stream.seek(0, os.SEEK_SET)
            self.assertEqual(stream.read(0), b"")
            self.assertEqual(stream.read(10), payload[:10].upper())
            stream.seek(5, os.SEEK_CUR)
            self.assertEqual(stream.read(5), payload[15:20].upper())
            stream.seek(-6, os.SEEK_END)
            self.assertEqual(stream.read(-1), payload[-6:].upper())

            # Seeking past EOF returns empty bytes on read.
            stream.seek(1000, os.SEEK_SET)
            self.assertEqual(stream.read(4), b"")

            with self.assertRaises(OSError):
                stream.seek(-1, os.SEEK_SET)
            with self.assertRaises(OSError):
                stream.seek(0, 99)
        finally:
            stream.close()

    def testMultiChunkDeflateStream(self):
        """Tests a >64 KiB compressed deflate stream with unconsumed_tail draining."""
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/deflate")
        raw_data = random.Random(42).randbytes(80 * 1024)
        compressed = zlib.compress(raw_data)
        self.assertGreater(len(compressed), 64 * 1024)

        stream = _TestDeflateStream(
            resolver_context, path_spec, compressed, buffer_size=4096
        )
        stream.Open()
        try:
            self.assertEqual(stream.read(), raw_data)
            self.assertEqual(stream.get_size(), len(raw_data))
        finally:
            stream.close()


if __name__ == "__main__":
    unittest.main()
