#!/usr/bin/env python3
"""Tests for gzip compressed stream file."""

# Note: do not rename file to gzip.py this can cause the exception:
# AttributeError: 'module' object has no attribute 'GzipFile'
# when using pip.

import gzip
import os
import random
import struct
import unittest
import zlib

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import gzipfile
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class GzipMemberTest(shared_test_lib.BaseTestCase):
    """Tests for the gzip member."""

    # pylint: disable=protected-access

    def _BuildGzipMemberData(
        self,
        uncompressed_data,
        comment=None,
        compression_method=8,
        extra_field=None,
        include_hcrc=False,
        original_filename=None,
        signature=0x8B1F,
    ):
        """Builds raw gzip member bytes with optional header fields.

        Args:
          uncompressed_data (bytes): uncompressed payload.
          comment (Optional[bytes]): optional FCOMMENT field bytes.
          compression_method (Optional[int]): gzip compression method.
          extra_field (Optional[bytes]): optional FEXTRA field bytes.
          include_hcrc (Optional[bool]): True to include a 2-byte FHCRC field.
          original_filename (Optional[bytes]): optional FNAME field bytes.
          signature (Optional[int]): gzip signature.

        Returns:
          bytes: gzip member bytes.
        """
        flags = 0
        header_parts = []
        if extra_field is not None:
            flags |= gzipfile.GzipMember._FLAG_FEXTRA
            header_parts.append(struct.pack("<H", len(extra_field)))
            header_parts.append(extra_field)
        if original_filename is not None:
            flags |= gzipfile.GzipMember._FLAG_FNAME
            header_parts.append(original_filename + b"\x00")
        if comment is not None:
            flags |= gzipfile.GzipMember._FLAG_FCOMMENT
            header_parts.append(comment + b"\x00")
        if include_hcrc:
            flags |= gzipfile.GzipMember._FLAG_FHCRC
            header_parts.append(b"\x00\x00")

        header = struct.pack(
            "<HBBIBB", signature, compression_method, flags, 12345, 0, 3
        )

        compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        compressed = compressor.compress(uncompressed_data) + compressor.flush()
        footer = struct.pack(
            "<II", zlib.crc32(uncompressed_data) & 0xFFFFFFFF, len(uncompressed_data)
        )

        return b"".join([header, *header_parts, compressed, footer])

    def _OpenFakeFileObject(self, file_data):
        """Opens a fake file-like object.

        Args:
          file_data (bytes): data of the fake file.

        Returns:
          FakeFile: fake file-like object.
        """
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/test.gz")
        file_object = fake_file_io.FakeFile(resolver_context, path_spec, file_data)
        file_object.Open()
        return file_object

    def testReadMemberHeaderOptions(self):
        """Tests reading optional gzip member header fields."""
        member_data = self._BuildGzipMemberData(
            b"hello world",
            extra_field=b"EX",
            original_filename=b"hello.txt",
            comment=b"a comment",
            include_hcrc=True,
        )
        file_object = self._OpenFakeFileObject(member_data)
        try:
            member = gzipfile.GzipMember(file_object, 0, 0)
            self.assertEqual(member.original_filename, "hello.txt")
            self.assertEqual(member.comment, "a comment")
            self.assertEqual(member.modification_time, 12345)
            self.assertEqual(member.operating_system, 3)
            self.assertEqual(member.uncompressed_data_size, 11)
            self.assertEqual(member.ReadAtOffset(0), b"hello world")
        finally:
            file_object.close()

    def testReadMemberHeaderErrors(self):
        """Tests error handling when reading invalid gzip member headers."""
        test_data = self._BuildGzipMemberData(b"hello", signature=0x1234)
        file_object = self._OpenFakeFileObject(test_data)
        try:
            with self.assertRaises(errors.FileFormatError):
                gzipfile.GzipMember(file_object, 0, 0)
        finally:
            file_object.close()

        test_data = self._BuildGzipMemberData(b"hello", compression_method=9)
        file_object = self._OpenFakeFileObject(test_data)
        try:
            with self.assertRaises(errors.FileFormatError):
                gzipfile.GzipMember(file_object, 0, 0)
        finally:
            file_object.close()

    def testCacheAndReadAtOffset(self):
        """Tests caching, FlushCache, _LoadDataIntoCache, and ReadAtOffset."""
        payload = bytes(range(256)) * 4
        member_data = self._BuildGzipMemberData(payload)
        file_object = self._OpenFakeFileObject(member_data)
        try:
            member = gzipfile.GzipMember(file_object, 0, 0)

            with self.assertRaises(ValueError):
                member.ReadAtOffset(0, size=-1)

            with self.assertRaises(ValueError):
                member.ReadAtOffset(-1, size=4)

            self.assertEqual(member.ReadAtOffset(0, size=0), b"")
            self.assertEqual(member.ReadAtOffset(len(payload), size=4), b"")
            self.assertEqual(member.ReadAtOffset(0, size=None), payload)
            self.assertEqual(
                member.ReadAtOffset(10, size=len(payload) + 100), payload[10:]
            )

            # Flush cache and test _GetCacheSize when empty, then reload via
            # _LoadDataIntoCache at a non-zero offset.
            member.FlushCache()
            self.assertEqual(member._GetCacheSize(), 0)
            self.assertFalse(member._IsCacheFull())

            self.assertEqual(member.ReadAtOffset(100, size=16), payload[100:116])
            self.assertGreater(member._GetCacheSize(), 0)

            # Seek backwards before _cache_start_offset to trigger FlushCache and
            # _ResetDecompressorState inside _LoadDataIntoCache.
            member._decompressor_state.uncompressed_offset = 200
            self.assertEqual(member.ReadAtOffset(10, size=16), payload[10:26])

            # Test cache-full branch with a small cache limit and small read size.
            setattr(member, "_UNCOMPRESSED_DATA_CACHE_SIZE", 32)
            member.FlushCache()
            setattr(member._decompressor_state, "_MAXIMUM_READ_SIZE", 16)
            self.assertEqual(member.ReadAtOffset(500, size=16), payload[500:516])
            self.assertTrue(member._IsCacheFull())

            # Read beyond _cache_end_offset to trigger cache eviction and reload.
            self.assertEqual(member.ReadAtOffset(900, size=16), payload[900:916])

            # Test seeking backward when decompressor is already ahead of offset.
            member.FlushCache()
            member._decompressor_state.uncompressed_offset = 200
            member._LoadDataIntoCache(file_object, 10)
            self.assertEqual(member.ReadAtOffset(10, size=16), payload[10:26])
        finally:
            file_object.close()


class GzipCompressedStreamTest(shared_test_lib.BaseTestCase):
    """Tests a gzip compressed stream file-like object."""

    # pylint: disable=protected-access

    def _OpenFakeFileObject(self, resolver_context, file_data):
        """Opens a fake file-like object.

        Args:
          resolver_context (Context): resolver context.
          file_data (bytes): data of the fake file.

        Returns:
          FakeFile: fake file-like object.
        """
        path_spec = fake_path_spec.FakePathSpec(location="/test.gz")
        file_object = fake_file_io.FakeFile(resolver_context, path_spec, file_data)
        file_object.Open()
        return file_object

    def testOpenClose(self):
        """Test the Open and Close functions."""
        test_path = self._GetTestFilePath(["syslog.gz"])
        self._SkipIfPathNotExists(test_path)

        test_file = gzipfile.GzipCompressedStream()

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(test_os_path_spec)

        test_file.Open(file_object)

        try:
            self.assertEqual(len(test_file.members), 1)
            self.assertEqual(test_file.get_size(), 1247)

            with self.assertRaises(ValueError):
                test_file._GetMemberForOffset(-1)

            with self.assertRaises(ValueError):
                test_file._GetMemberForOffset(1247)

        finally:
            test_file.close()

        with self.assertRaises(OSError):
            test_file.seek(0)

        with self.assertRaises(OSError):
            test_file.get_offset()

        with self.assertRaises(OSError):
            test_file.get_size()

    def testOpenWithUnsupportedMemberHeader(self):
        """Test the Open function with an unsupported member header."""
        test_data_values = [
            # Data with a gzip signature and an unsupported compression method.
            (
                b"\x1f\x8b\x0b\x81\x34\x45\xcf\x01\x00\x00\x00\x00\xbd\x19"
                b"\x2f\xb3\x46\x9f\xce\x01\x00\x00\x00\x00\x00\x00\x00\x00"
            ),
            # Data with a gzip signature and reserved flags set.
            (
                b"\x1f\x8b\x08\xe0\x00\x00\x00\x00\x00\x03\x03\x00\x00\x00"
                b"\x00\x00\x00\x00\x00\x00"
            ),
        ]

        for test_data in test_data_values:
            resolver_context = context.Context()
            path_spec = fake_path_spec.FakePathSpec(location="/test.gz")
            file_object = fake_file_io.FakeFile(resolver_context, path_spec, test_data)
            file_object.Open()

            test_file = gzipfile.GzipCompressedStream()

            with self.assertRaises(errors.FileFormatError):
                test_file.Open(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        test_path = self._GetTestFilePath(["syslog.gz"])
        self._SkipIfPathNotExists(test_path)

        test_file = gzipfile.GzipCompressedStream()

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(test_os_path_spec)

        test_file.Open(file_object)

        try:
            test_file.seek(177)
            self.assertEqual(test_file.read(5), b"53:01")

            self.assertEqual(test_file.get_offset(), 182)

            test_file.seek(-10, os.SEEK_END)
            self.assertEqual(test_file.read(5), b"times")

            test_file.seek(2, os.SEEK_CUR)
            self.assertEqual(test_file.read(2), b"--")

            # Conforming to the POSIX seek the offset can exceed the file size
            # but reading will result in no data being returned.
            test_file.seek(2000, os.SEEK_SET)
            self.assertEqual(test_file.get_offset(), 2000)
            self.assertEqual(test_file.read(2), b"")

            # Test with an invalid offset.
            with self.assertRaises(OSError):
                test_file.seek(-10, os.SEEK_SET)

            # On error the offset should not change.
            self.assertEqual(test_file.get_offset(), 2000)

            # Test with an invalid whence.
            with self.assertRaises(OSError):
                test_file.seek(10, 5)

            # On error the offset should not change.
            self.assertEqual(test_file.get_offset(), 2000)

        finally:
            test_file.close()

    def testRead(self):
        """Test the read functionality."""
        test_path = self._GetTestFilePath(["syslog.gz"])
        self._SkipIfPathNotExists(test_path)

        test_file = gzipfile.GzipCompressedStream()

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(test_os_path_spec)

        test_file.Open(file_object)

        try:
            test_file.seek(167, os.SEEK_SET)

            self.assertEqual(test_file.get_offset(), 167)

            expected_data = (
                b"Jan 22 07:53:01 myhostname.myhost.com CRON[31051]: (root) CMD "
                b"(touch /var/run/crond.somecheck)\n"
            )

            data = test_file.read(95)
            self.assertEqual(data, expected_data)

            self.assertEqual(test_file.get_offset(), 262)

        finally:
            test_file.close()

    def testReadCorrupt(self):
        """Tests reading a file that is corrupt."""
        # The corrupt gzip has no member footer.
        test_path = self._GetTestFilePath(["corrupt1.gz"])
        self._SkipIfPathNotExists(test_path)

        test_file = gzipfile.GzipCompressedStream()

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(test_os_path_spec)

        test_file.Open(file_object)

        try:
            self.assertEqual(test_file.uncompressed_data_size, 2994187)

        finally:
            test_file.close()

    def testReadTrailingZeroPadding(self):
        """Tests reading a file with trailing 0-byte padding after the last member."""
        resolver_context = context.Context()

        for padding_size in (1, 16, 1024):
            file_data = b"".join(
                [
                    gzip.compress(b"hello"),
                    gzip.compress(b" world"),
                    b"\0" * padding_size,
                ]
            )
            file_object = self._OpenFakeFileObject(resolver_context, file_data)

            test_file = gzipfile.GzipCompressedStream()
            test_file.Open(file_object)

            try:
                self.assertEqual(len(test_file.members), 2)
                self.assertEqual(test_file.uncompressed_data_size, 11)
                self.assertEqual(test_file.read(11), b"hello world")

            finally:
                test_file.close()
                file_object.close()

    def testReadTrailingData(self):
        """Tests reading a file with trailing data that is not 0-byte padding."""
        resolver_context = context.Context()

        file_data = b"".join([gzip.compress(b"hello"), b"\0" * 16, b"garbage"])
        file_object = self._OpenFakeFileObject(resolver_context, file_data)

        test_file = gzipfile.GzipCompressedStream()

        try:
            with self.assertRaises(errors.FileFormatError):
                test_file.Open(file_object)

        finally:
            test_file.close()
            file_object.close()

    def testReadTruncatedLastMember(self):
        """Tests reading a file where the last member is truncated."""
        resolver_context = context.Context()

        uncompressed_data = b"".join(
            [f"{index:08d} line of test data\n".encode() for index in range(2000)]
        )
        first_member = gzip.compress(b"hello")
        last_member = gzip.compress(uncompressed_data)

        test_cases = [
            # Footer truncated to 1 - 7 bytes.
            (size, uncompressed_data)
            for size in range(len(last_member) - 7, len(last_member))
        ]
        # Footer missing.
        test_cases.append((len(last_member) - 8, uncompressed_data))
        # Compressed data truncated, only the data that can be decompressed is read.
        decompressor = zlib.decompressobj(-zlib.MAX_WBITS)
        truncated_size = len(last_member) // 2
        test_cases.append(
            (truncated_size, decompressor.decompress(last_member[10:truncated_size]))
        )

        for truncated_size, expected_data in test_cases:
            file_data = b"".join([first_member, last_member[:truncated_size]])
            file_object = self._OpenFakeFileObject(resolver_context, file_data)

            test_file = gzipfile.GzipCompressedStream()
            test_file.Open(file_object)

            try:
                self.assertEqual(len(test_file.members), 2)

                expected_data = b"".join([b"hello", expected_data])
                self.assertTrue(uncompressed_data.startswith(expected_data[5:]))
                self.assertEqual(test_file.uncompressed_data_size, len(expected_data))
                self.assertEqual(test_file.read(len(expected_data)), expected_data)

                last_member_object = test_file.members[-1]
                self.assertEqual(last_member_object.member_end_offset, len(file_data))

            finally:
                test_file.close()
                file_object.close()

    def testReadTruncatedEmptyLastMember(self):
        """Tests reading a file where the last member is empty and truncated."""
        resolver_context = context.Context()

        # Truncate the footer of the last member to 4 bytes.
        file_data = b"".join([gzip.compress(b"hello"), gzip.compress(b"")[:-4]])
        file_object = self._OpenFakeFileObject(resolver_context, file_data)

        test_file = gzipfile.GzipCompressedStream()
        test_file.Open(file_object)

        try:
            self.assertEqual(len(test_file.members), 2)
            self.assertEqual(test_file.members[0].uncompressed_data_size, 5)
            self.assertEqual(test_file.members[1].uncompressed_data_size, 0)
            self.assertEqual(test_file.members[1].member_end_offset, len(file_data))
            self.assertEqual(test_file.uncompressed_data_size, 5)
            self.assertEqual(test_file.read(5), b"hello")

        finally:
            test_file.close()
            file_object.close()

    def testReadCorruptMember(self):
        """Tests reading a file where a member has corrupt compressed data."""
        resolver_context = context.Context()

        uncompressed_data = b"".join(
            [f"{index:08d} line of test data\n".encode() for index in range(2000)]
        )
        file_data = bytearray(gzip.compress(uncompressed_data))
        # Corrupt the compressed data with an invalid block type.
        file_data[10] |= 0x06

        file_object = self._OpenFakeFileObject(resolver_context, bytes(file_data))

        test_file = gzipfile.GzipCompressedStream()

        try:
            with self.assertRaises(errors.BackEndError):
                test_file.Open(file_object)

        finally:
            test_file.close()
            file_object.close()

    def testReadMultipleMembers(self):
        """Tests reading a file that contains multiple gzip members."""
        test_path = self._GetTestFilePath(["fsevents_000000000000b208"])
        self._SkipIfPathNotExists(test_path)

        test_file = gzipfile.GzipCompressedStream()

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(test_os_path_spec)

        test_file.Open(file_object)

        try:
            self.assertEqual(len(test_file.members), 2)

            file_start = test_file.read(4)
            self.assertEqual(file_start, b"1SLD")

            # Read the end of the second member
            test_file.seek(506631 - 4)
            file_end = test_file.read(4)
            self.assertEqual(file_end, b"\x02\x00\x80\x00")

            # Seek backwards, and read across a member boundary.
            test_file.seek(28530)
            self.assertEqual(test_file.read(6), b"OS\x00P\x07\x00")

            # Read with a size greater than the file size.
            test_file.seek(0)
            data = test_file.read(size=506631 + 4)
            self.assertEqual(len(data), 506631)
            self.assertEqual(data[-4:], b"\x02\x00\x80\x00")

        finally:
            test_file.close()

    def testReadDefaultCrossMemberCacheBoundaryAndEmptyMember(self):
        """Tests read(None), cross-member exact size, >2 MiB cache, and empty member."""
        resolver_context = context.Context()

        # Concatenated members including an empty trailing member.
        multi_data = b"".join(
            [
                gzip.compress(b"hello"),
                gzip.compress(b" world12345"),
                gzip.compress(b""),
            ]
        )
        file_object = self._OpenFakeFileObject(resolver_context, multi_data)
        test_file = gzipfile.GzipCompressedStream()
        test_file.Open(file_object)
        try:
            self.assertEqual(len(test_file.members), 3)
            self.assertEqual(test_file.read(), b"hello world12345")

            # Cross-member read returns exact requested byte count.
            test_file.seek(0)
            self.assertEqual(test_file.read(8), b"hello wo")
            self.assertEqual(test_file.get_offset(), 8)
            self.assertEqual(test_file.read(-1), b"rld12345")
        finally:
            test_file.close()
            file_object.close()

        # Closed stream returns empty members list and raises OSError on read().
        self.assertEqual(test_file.members, [])
        with self.assertRaises(OSError):
            test_file.read()

        # Sequential read past the 2 MiB cache boundary (decompression bomb safe).
        large_payload = (b"0123456789abcdef" * 64) * 2500  # 2,560,000 bytes > 2 MiB
        large_gzip = gzip.compress(large_payload)
        large_file_object = self._OpenFakeFileObject(resolver_context, large_gzip)
        large_stream = gzipfile.GzipCompressedStream()
        large_stream.Open(large_file_object)
        try:
            self.assertEqual(large_stream.get_size(), len(large_payload))
            member = large_stream._members[0]
            reset_calls = [0]
            original_reset = member._ResetDecompressorState

            def _CountingReset():
                reset_calls[0] += 1
                original_reset()

            member._ResetDecompressorState = _CountingReset

            chunks = []
            while True:
                chunk = large_stream.read(512 * 1024)
                if not chunk:
                    break
                chunks.append(chunk)
            self.assertEqual(b"".join(chunks), large_payload)
            # Forward streaming across the 2 MiB cache boundary must not reset
            # the decompressor on every cache miss (only at EOF).
            self.assertLessEqual(reset_calls[0], 2)
        finally:
            large_stream.close()
            large_file_object.close()

        # Truncated FHCRC header raises FileFormatError.
        truncated_fhcrc = b"\x1f\x8b\x08\x02\x00\x00\x00\x00\x00\x03\xaa"
        fhcrc_file_object = self._OpenFakeFileObject(resolver_context, truncated_fhcrc)
        fhcrc_stream = gzipfile.GzipCompressedStream()
        try:
            with self.assertRaises(errors.FileFormatError):
                fhcrc_stream.Open(fhcrc_file_object)
        finally:
            fhcrc_file_object.close()

        # Header-only truncated gzip does not raise UnboundLocalError.
        header_only = b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03"
        truncated_file_object = self._OpenFakeFileObject(resolver_context, header_only)
        truncated_stream = gzipfile.GzipCompressedStream()
        truncated_stream.Open(truncated_file_object)
        try:
            self.assertEqual(truncated_stream.get_size(), 0)
            self.assertEqual(truncated_stream.read(), b"")
        finally:
            truncated_stream.close()
            truncated_file_object.close()

        # Truncated FEXTRA field raises FileFormatError.
        truncated_fextra = b"\x1f\x8b\x08\x04\x00\x00\x00\x00\x00\x03\xff\x00ab"
        fextra_file_object = self._OpenFakeFileObject(
            resolver_context, truncated_fextra
        )
        fextra_stream = gzipfile.GzipCompressedStream()
        try:
            with self.assertRaises(errors.FileFormatError):
                fextra_stream.Open(fextra_file_object)
        finally:
            fextra_file_object.close()

        # Member count cap raises FileFormatError.
        four_members = b"".join([gzip.compress(b"x") for _ in range(4)])
        capped_file_object = self._OpenFakeFileObject(resolver_context, four_members)
        capped_stream = gzipfile.GzipCompressedStream()
        setattr(capped_stream, "_MAXIMUM_NUMBER_OF_MEMBERS", 3)
        try:
            with self.assertRaises(errors.FileFormatError):
                capped_stream.Open(capped_file_object)
        finally:
            capped_file_object.close()

        # Multi-member stream exceeding total cache budget keeps cached bytes bounded.
        multi_member_payloads = [bytes([index % 251]) * 1024 for index in range(10)]
        budget_data = b"".join(gzip.compress(chunk) for chunk in multi_member_payloads)
        budget_file_object = self._OpenFakeFileObject(resolver_context, budget_data)
        budget_stream = gzipfile.GzipCompressedStream()
        setattr(budget_stream, "_MAXIMUM_TOTAL_CACHE_SIZE", 4096)
        budget_stream.Open(budget_file_object)
        try:
            self.assertEqual(budget_stream.read(), b"".join(multi_member_payloads))
            total_cached = sum(
                member._GetCacheSize() for member in budget_stream._members
            )
            self.assertLessEqual(total_cached, 2048)
        finally:
            budget_stream.close()
            budget_file_object.close()

        # >64 KiB compressed payload decompresses completely across buffer boundaries.
        incompressible = random.Random(42).randbytes(80 * 1024)
        large_compressed = gzip.compress(incompressible)
        self.assertGreater(len(large_compressed), 64 * 1024)
        large_comp_obj = self._OpenFakeFileObject(resolver_context, large_compressed)
        large_comp_stream = gzipfile.GzipCompressedStream()
        large_comp_stream.Open(large_comp_obj)
        try:
            self.assertEqual(large_comp_stream.get_size(), len(incompressible))
            self.assertEqual(large_comp_stream.read(), incompressible)
        finally:
            large_comp_stream.close()
            large_comp_obj.close()

        # Empty (0-byte) gzip stream raises FileFormatError.
        empty_obj = self._OpenFakeFileObject(resolver_context, b"")
        try:
            with self.assertRaises(errors.FileFormatError):
                gzipfile.GzipCompressedStream().Open(empty_obj)
        finally:
            empty_obj.close()

        # Gzip member exceeding _MAXIMUM_UNCOMPRESSED_DATA_SIZE raises FileFormatError.
        bomb_obj = self._OpenFakeFileObject(
            resolver_context, gzip.compress(b"Z" * 1024)
        )
        capped_uncompressed = gzipfile.GzipCompressedStream()
        setattr(capped_uncompressed, "_MAXIMUM_UNCOMPRESSED_DATA_SIZE", 128)
        try:
            with self.assertRaises(errors.FileFormatError):
                capped_uncompressed.Open(bomb_obj)
        finally:
            bomb_obj.close()

        # >2 MiB gzip member preceded by >64 KiB of empty RFC 1951 stored blocks
        # (a 64 KiB read chunk producing 0 uncompressed bytes) reads completely.
        padded_payload = b"P" * (2 * 1024 * 1024 + 4096)
        deflate_obj = zlib.compressobj(level=1, wbits=-zlib.MAX_WBITS)
        raw_deflate = deflate_obj.compress(padded_payload) + deflate_obj.flush()
        empty_stored_blocks = b"\x00\x00\x00\xff\xff" * 13200
        gzip_header = b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03"
        crc32_value = zlib.crc32(padded_payload) & 0xFFFFFFFF
        size_mod32 = len(padded_payload) & 0xFFFFFFFF
        gzip_footer = crc32_value.to_bytes(4, "little") + size_mod32.to_bytes(
            4, "little"
        )
        padded_gzip = gzip_header + empty_stored_blocks + raw_deflate + gzip_footer
        padded_file_object = self._OpenFakeFileObject(resolver_context, padded_gzip)
        padded_stream = gzipfile.GzipCompressedStream()
        padded_stream.Open(padded_file_object)
        try:
            self.assertEqual(padded_stream.get_size(), len(padded_payload))
            self.assertEqual(padded_stream.read(16), b"P" * 16)
        finally:
            padded_stream.close()
            padded_file_object.close()


if __name__ == "__main__":
    unittest.main()
