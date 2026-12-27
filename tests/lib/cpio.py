#!/usr/bin/env python3
"""Tests for Copy in and out (CPIO) archive file."""

import io
import struct
import types
import unittest

from dtfabric import errors as dtfabric_errors

from dfvfs.lib import cpio
from dfvfs.lib import data_format
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class _BytesFile(io.BytesIO):
    """BytesIO with get_size."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def get_size(self):
        """Returns byte length."""
        return len(self.getvalue())


class _FailReadFile:
    """File object whose read raises OSError."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def seek(self, _offset, _whence=0):
        """No-op seek."""

    def read(self, _size):
        """Raises OSError."""
        raise OSError("disk error")


class CPIOArchiveFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests for Copy in and out (CPIO) archive file entry."""

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = cpio.CPIOArchiveFileEntry()
        self.assertIsNotNone(file_entry)


class CPIOArchiveFileTest(shared_test_lib.BaseTestCase):
    """Tests for Copy in and out (CPIO) archive file."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testReadFileEntryOnBinary(self):
        """Tests the _ReadFileEntry function on binary format."""
        test_file = cpio.CPIOArchiveFile()
        test_file.file_format = "bin-little-endian"

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        file_entry = test_file._ReadFileEntry(file_object, 0)
        self.assertEqual(file_entry.data_size, 1247)

    def testReadFileEntryOnNewASCII(self):
        """Tests the _ReadFileEntry function on new ASCII format."""
        test_file = cpio.CPIOArchiveFile()
        test_file.file_format = "newc"

        test_path = self._GetTestFilePath(["syslog.newc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        file_entry = test_file._ReadFileEntry(file_object, 0)
        self.assertEqual(file_entry.data_size, 1247)

    def testReadFileEntryOnNewASCIIWithCRC(self):
        """Tests the _ReadFileEntry function on new ASCII with CRC format."""
        test_file = cpio.CPIOArchiveFile()
        test_file.file_format = "crc"

        test_path = self._GetTestFilePath(["syslog.crc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        file_entry = test_file._ReadFileEntry(file_object, 0)
        self.assertEqual(file_entry.data_size, 1247)

    def testReadFileEntryOnPortableASCII(self):
        """Tests the _ReadFileEntry function on portable ASCII format."""
        test_file = cpio.CPIOArchiveFile()
        test_file.file_format = "odc"

        test_path = self._GetTestFilePath(["syslog.odc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        file_entry = test_file._ReadFileEntry(file_object, 0)
        self.assertEqual(file_entry.data_size, 1247)

    def testReadFileEntriesOnBinary(self):
        """Tests the _ReadFileEntries function on binary format."""
        test_file = cpio.CPIOArchiveFile()
        test_file.file_format = "bin-little-endian"

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file._file_size = file_object.get_size()
        test_file._ReadFileEntries(file_object)
        self.assertEqual(len(test_file._file_entries), 1)

    def testFileEntryExistsByPathOnBinary(self):
        """Tests the FileEntryExistsByPath function on binary format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        result = test_file.FileEntryExistsByPath("syslog")
        self.assertTrue(result)

        result = test_file.FileEntryExistsByPath("bogus")
        self.assertFalse(result)

        test_file.Close()

    def testGetFileEntriesOnBinary(self):
        """Tests the GetFileEntries function on binary format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        file_entries = list(test_file.GetFileEntries())
        self.assertEqual(len(file_entries), 1)

        test_file.Close()

        file_entries = list(test_file.GetFileEntries())
        self.assertEqual(len(file_entries), 0)

    def testGetFileEntryByPathOnBinary(self):
        """Tests the GetFileEntryByPath function on binary format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        file_entry = test_file.GetFileEntryByPath("syslog")
        self.assertIsNotNone(file_entry)

        file_entry = test_file.GetFileEntryByPath("bogus")
        self.assertIsNone(file_entry)

        test_file.Close()

    # TODO: add tests for FileEntryExistsByPath
    # TODO: add tests for GetFileEntries
    # TODO: add tests for GetFileEntryByPath

    def testOpenAndCloseOnBinary(self):
        """Tests the Open and Close functions on binary format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        self.assertEqual(test_file.file_format, "bin-little-endian")

        test_file.Close()

    def testOpenAndCloseOnNewASCII(self):
        """Tests the Open and Close functions on new ASCII format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.newc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        self.assertEqual(test_file.file_format, "newc")

        test_file.Close()

    def testOpenAndCloseOnNewASCIIWithCRC(self):
        """Tests the Open and Close functions on new ASCII with CRC format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.crc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        self.assertEqual(test_file.file_format, "crc")

        test_file.Close()

    def testOpenAndCloseOnPortableASCII(self):
        """Tests the Open and Close functions on portable ASCII format."""
        test_file = cpio.CPIOArchiveFile()

        test_path = self._GetTestFilePath(["syslog.odc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        test_file.Open(file_object)

        self.assertEqual(test_file.file_format, "odc")

        test_file.Close()

    def testEdgeCasesAndDataFormatErrors(self):
        """Tests CPIO edge cases and DataFormat error handling."""
        test_file = cpio.CPIOArchiveFile()

        # Closed state returns False / None.
        self.assertFalse(test_file.FileEntryExistsByPath("syslog"))
        self.assertIsNone(test_file.GetFileEntryByPath("syslog"))

        # Unsupported CPIO signature raises OSError.
        with self.assertRaises(OSError):
            test_file.Open(_BytesFile(b"NOT_CPIO_DATA"))

        # Big-endian binary CPIO with duplicate entry path.
        def _MakeBigEndianEntry(name, data):
            """Builds a single big-endian binary CPIO record."""
            name_bytes = name.encode("utf-8") + b"\x00"
            size = len(data)
            header = struct.pack(
                ">HHHHHHHHHHHHH",
                0x71C7,
                0,
                1,
                0o100644,
                0,
                0,
                1,
                0,
                0,
                0,
                len(name_bytes),
                (size >> 16) & 0xFFFF,
                size & 0xFFFF,
            )
            name_padding = b"\x00" * (len(name_bytes) % 2)
            data_padding = b"\x00" * (len(data) % 2)
            return header + name_bytes + name_padding + data + data_padding

        big_endian_archive = (
            _MakeBigEndianEntry("dup.txt", b"abc")
            + _MakeBigEndianEntry("dup.txt", b"def")
            + _MakeBigEndianEntry("TRAILER!!!", b"")
        )
        big_endian_file = cpio.CPIOArchiveFile()
        big_endian_file.Open(_BytesFile(big_endian_archive))
        self.assertEqual(big_endian_file.file_format, "bin-big-endian")
        self.assertTrue(big_endian_file.FileEntryExistsByPath("dup.txt"))
        big_endian_file.Close()

        # Corrupt ODC and NEWC headers raise FileFormatError on int conversion.
        odc_bad = _BytesFile(b"070707" + b"Z" * 70)
        odc_file = cpio.CPIOArchiveFile()
        odc_file.file_format = "odc"
        with self.assertRaises(errors.FileFormatError):
            odc_file._ReadFileEntry(odc_bad, 0)

        newc_bad = _BytesFile(b"070701" + b"Z" * 104)
        newc_file = cpio.CPIOArchiveFile()
        newc_file.file_format = "newc"
        with self.assertRaises(errors.FileFormatError):
            newc_file._ReadFileEntry(newc_bad, 0)

        # DataFormat error handling: missing file object, short read, OSError,
        # MappingError, and stagnant variable-size GetSizeHint loop.
        test_data_format = data_format.DataFormat()
        with self.assertRaises(ValueError):
            test_data_format._ReadData(None, 0, 4)

        with self.assertRaises(errors.FileFormatError):
            test_data_format._ReadData(_BytesFile(b"ab"), 0, 4)

        with self.assertRaises(errors.FileFormatError):
            test_data_format._ReadData(_FailReadFile(), 0, 4)

        def _RaiseMappingError(_data, **_kwargs):
            """Raises MappingError."""
            raise dtfabric_errors.MappingError("bad map")

        def _RaiseTooSmall(_data, **_kwargs):
            """Raises ByteStreamTooSmallError."""
            raise dtfabric_errors.ByteStreamTooSmallError("too small")

        mapping_error_map = types.SimpleNamespace(
            name="test_struct",
            GetSizeHint=lambda context=None: 4,
            MapByteStream=_RaiseMappingError,
        )
        with self.assertRaises(errors.FileFormatError):
            test_data_format._ReadStructureFromFileObject(
                _BytesFile(b"1234"), 0, mapping_error_map
            )

        stagnant_map = types.SimpleNamespace(
            name="test_struct",
            GetSizeHint=lambda context=None: 4,
            MapByteStream=_RaiseTooSmall,
        )
        with self.assertRaises(errors.FileFormatError):
            test_data_format._ReadStructureFromFileObject(
                _BytesFile(b"1234"), 0, stagnant_map
            )

        # Closed ReadDataAtOffset raises OSError.
        with self.assertRaises(OSError):
            test_file.ReadDataAtOffset(0, 4)

    def testMalformedCPIOHeadersRejected(self):
        """Tests that crafted CPIO headers cannot loop forever or over-read."""

        def _MakeNewcEntry(path_size_hex, file_size_hex, payload=b""):
            """Builds a newc CPIO header with raw hex size fields."""
            header = (
                b"070701"
                + b"00000001"  # inode
                + b"000081a4"  # mode
                + b"00000000"  # uid
                + b"00000000"  # gid
                + b"00000001"  # nlink
                + b"00000000"  # mtime
                + file_size_hex  # filesize
                + b"00000000" * 4  # devmajor/minor, rdevmajor/minor
                + path_size_hex  # namesize
                + b"00000000"  # check
            )
            return header + payload

        # Negative file_size that would otherwise make entry.size == 0.
        negative_size_archive = _MakeNewcEntry(b"00000002", b"-0000070", b"a\x00")
        with self.assertRaises(errors.FileFormatError):
            cpio.CPIOArchiveFile().Open(_BytesFile(negative_size_archive))

        # Negative path_size (would call read(-1)).
        negative_path_archive = _MakeNewcEntry(b"      -1", b"00000000", b"a\x00")
        with self.assertRaises(errors.FileFormatError):
            cpio.CPIOArchiveFile().Open(_BytesFile(negative_path_archive))

        # Oversized path_size (> 64 KiB).
        huge_path_archive = _MakeNewcEntry(b"FFFFFFFF", b"00000000", b"a\x00")
        with self.assertRaises(errors.FileFormatError):
            cpio.CPIOArchiveFile().Open(_BytesFile(huge_path_archive))

        # File size exceeding archive length.
        oversized_file_archive = _MakeNewcEntry(b"00000002", b"00001000", b"a\x00")
        with self.assertRaises(errors.FileFormatError):
            cpio.CPIOArchiveFile().Open(_BytesFile(oversized_file_archive))

        # Invalid signature on second entry.
        valid_entry = _MakeNewcEntry(b"00000002", b"00000000", b"a\x00")
        bad_second = valid_entry + b"BADSIG" + b"0" * 104
        with self.assertRaises(errors.FileFormatError):
            cpio.CPIOArchiveFile().Open(_BytesFile(bad_second))

        # Non-UTF-8 path decoded with backslashreplace instead of crashing.
        trailer = _MakeNewcEntry(
            b"0000000b", b"00000000", b"TRAILER!!!\x00\x00\x00\x00"
        )
        non_utf8_archive = (
            _MakeNewcEntry(b"00000003", b"00000000", b"\xffa\x00\x00\x00\x00") + trailer
        )
        archive_file = cpio.CPIOArchiveFile()
        archive_file.Open(_BytesFile(non_utf8_archive))
        self.assertTrue(archive_file.FileEntryExistsByPath("\\xffa"))
        archive_file.Close()

        # Archive exceeding _MAXIMUM_NUMBER_OF_FILE_ENTRIES raises FileFormatError,
        # including when entries reuse duplicate paths.
        two_entry_archive = (
            _MakeNewcEntry(b"00000002", b"00000000", b"a\x00")
            + _MakeNewcEntry(b"00000002", b"00000000", b"b\x00")
            + trailer
        )
        capped_archive = cpio.CPIOArchiveFile()
        setattr(capped_archive, "_MAXIMUM_NUMBER_OF_FILE_ENTRIES", 1)
        with self.assertRaises(errors.FileFormatError):
            capped_archive.Open(_BytesFile(two_entry_archive))

        duplicate_archive = (
            _MakeNewcEntry(b"00000002", b"00000000", b"a\x00")
            + _MakeNewcEntry(b"00000002", b"00000000", b"a\x00")
            + trailer
        )
        capped_dup_archive = cpio.CPIOArchiveFile()
        setattr(capped_dup_archive, "_MAXIMUM_NUMBER_OF_FILE_ENTRIES", 1)
        with self.assertRaises(errors.FileFormatError):
            capped_dup_archive.Open(_BytesFile(duplicate_archive))

        # Colliding regular file 'foo' followed by directory 'foo' keeps the
        # regular file accessible via GetFileEntryByPath while GetFileEntries
        # yields every entry in archive order.
        directory_foo_header = (
            b"070701"
            + b"00000002"  # inode
            + b"000041ed"  # S_IFDIR | 0o755
            + b"00000000"
            + b"00000000"
            + b"00000002"
            + b"00000000"
            + b"00000000"
            + b"00000000" * 4
            + b"00000004"  # len("foo\0")
            + b"00000000"
            + b"foo\x00\x00\x00"
        )
        file_foo = _MakeNewcEntry(b"00000004", b"00000004", b"foo\x00\x00\x00DATA")
        child_bar = _MakeNewcEntry(
            b"00000008", b"00000002", b"foo/bar\x00\x00\x00HI\x00\x00"
        )
        colliding_archive = cpio.CPIOArchiveFile()
        colliding_archive.Open(
            _BytesFile(file_foo + directory_foo_header + child_bar + trailer)
        )
        self.assertEqual(len(list(colliding_archive.GetFileEntries())), 3)
        foo_entry = colliding_archive.GetFileEntryByPath("foo")
        self.assertIsNotNone(foo_entry)
        self.assertEqual(foo_entry.data_size, 4)
        colliding_archive.Close()


if __name__ == "__main__":
    unittest.main()
