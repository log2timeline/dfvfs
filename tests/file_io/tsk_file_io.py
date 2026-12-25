#!/usr/bin/env python3
"""Tests for the file-like object implementation using the SleuthKit (TSK)."""

import os
import types
import unittest

import pytsk3

from dfvfs.file_io import tsk_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class _FakeIterableTSKFile:
    """Fake pytsk3.File iterable over attributes."""

    info = types.SimpleNamespace(
        meta=types.SimpleNamespace(size=10, type=pytsk3.TSK_FS_META_TYPE_REG)
    )

    def __iter__(self):
        return iter(
            [
                types.SimpleNamespace(info=None),
                types.SimpleNamespace(
                    info=types.SimpleNamespace(
                        id=2,
                        name=b"\xff\xfe",
                        size=7,
                        type=pytsk3.TSK_FS_ATTR_TYPE_NTFS_DATA,
                    )
                ),
            ]
        )


class TSKFileTestExt2(test_lib.Ext2ImageFileTestCase):
    """Tests the SleuthKit (TSK) file-like object on ext2."""

    _IDENTIFIER_ANOTHER_FILE = 15
    _IDENTIFIER_PASSWORDS_TXT = 14

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an inode."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 116)

        # TODO: add a failing scenario.

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 116)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            file_object.Open()

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 22)

        file_object.seek(10)
        self.assertEqual(file_object.read(5), b"other")
        self.assertEqual(file_object.get_offset(), 15)

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"her f")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"e.")

        # Conforming to the POSIX seek the offset can exceed the file size
        # but reading will result in no data being returned.
        file_object.seek(300, os.SEEK_SET)
        self.assertEqual(file_object.get_offset(), 300)
        self.assertEqual(file_object.read(2), b"")

        with self.assertRaises(OSError):
            file_object.seek(-10, os.SEEK_SET)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

        with self.assertRaises(OSError):
            file_object.seek(10, 5)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        file_object.Open()
        read_buffer = file_object.read()

        expected_buffer = (
            b"place,user,password\n"
            b"bank,joesmith,superrich\n"
            b"alarm system,-,1234\n"
            b"treasure chest,-,1111\n"
            b"uber secret laire,admin,admin\n"
        )

        self.assertEqual(read_buffer, expected_buffer)

        # Reads exceeding _MAXIMUM_READ_CHUNK_SIZE are chunked transparently.
        file_object.seek(0, os.SEEK_SET)
        setattr(file_object, "_MAXIMUM_READ_CHUNK_SIZE", 16)
        self.assertEqual(file_object.read(), expected_buffer)

        # TODO: add boundary scenarios.


class TSKFileTestFAT12(test_lib.FAT12ImageFileTestCase):
    """Tests the SleuthKit (TSK) file-like object on FAT-12."""

    _IDENTIFIER_ANOTHER_FILE = 584
    _IDENTIFIER_PASSWORDS_TXT = 7

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["fat12.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestRead(file_object)


class TSKFileTestHFS(test_lib.HFSImageFileTestCase):
    """Tests the SleuthKit (TSK) file-like object on HFS."""

    _IDENTIFIER_ANOTHER_FILE = 21
    _IDENTIFIER_PASSWORDS_TXT = 20

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["hfsplus.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestRead(file_object)

    def testReadResourceFork(self):
        """Test the read functionality on a resource fork."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            data_stream="rsrc",
            inode=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestReadResourceFork(file_object)


class TSKFileTestNTFS(test_lib.NTFSImageFileTestCase):
    """Tests the SleuthKit (TSK) file-like object on NTFS."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ntfs.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._os_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseMFTEntry(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._os_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._MFT_ENTRY_ANOTHER_FILE,
            parent=self._os_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._os_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestRead(file_object)

    def testReadADS(self):
        """Test the read functionality on an alternate data stream (ADS)."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            data_stream="$SDS",
            location="/$Secure",
            inode=9,
            parent=self._os_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestReadADS(file_object)

    def testEdgeCasesAndErrors(self):
        """Tests TSKFile error handling and closed-state operations."""
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._os_path_spec,
        )
        closed_file = tsk_file_io.TSKFile(self._resolver_context, valid_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        # Missing file entry raises OSError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/does_not_exist",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            tsk_file_io.TSKFile(self._resolver_context, missing_path_spec).Open()

        # Non-regular file (directory) raises OSError.
        directory_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            tsk_file_io.TSKFile(self._resolver_context, directory_path_spec).Open()

        # Missing data stream raises OSError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            data_stream="NONEXISTENT",
            location="/passwords.txt",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            tsk_file_io.TSKFile(self._resolver_context, test_path_spec).Open()

        # Synthetic pytsk3.File missing info/meta/size/type and bad UTF-8 attr name.
        original_open_file_system = resolver.Resolver.OpenFileSystem
        try:
            for fake_tsk_file, expected_exception in (
                (types.SimpleNamespace(), OSError),
                (types.SimpleNamespace(info=types.SimpleNamespace()), OSError),
                (
                    types.SimpleNamespace(
                        info=types.SimpleNamespace(meta=types.SimpleNamespace())
                    ),
                    OSError,
                ),
                (
                    types.SimpleNamespace(
                        info=types.SimpleNamespace(meta=types.SimpleNamespace(size=10))
                    ),
                    OSError,
                ),
            ):
                fake_entry = types.SimpleNamespace(
                    GetTSKFile=lambda tsk_file=fake_tsk_file: tsk_file
                )
                resolver.Resolver.OpenFileSystem = classmethod(
                    lambda _cls, _path_spec, resolver_context=None, entry=fake_entry: (
                        types.SimpleNamespace(
                            GetFileEntryByPathSpec=lambda _path_spec: entry
                        )
                    )
                )
                with self.assertRaises(expected_exception):
                    tsk_file_io.TSKFile(self._resolver_context, valid_path_spec).Open()

            # Attribute with info=None (skipped) and attribute with invalid UTF-8
            # name opens cleanly using backslash-escaped name matching TSKDataStream.
            fake_entry = types.SimpleNamespace(GetTSKFile=_FakeIterableTSKFile)
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    GetFileEntryByPathSpec=lambda _path_spec: fake_entry
                )
            )
            escaped_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK,
                data_stream="\\xff\\xfe",
                location="/passwords.txt",
                parent=self._os_path_spec,
            )
            escaped_file = tsk_file_io.TSKFile(self._resolver_context, escaped_spec)
            escaped_file.Open()
            self.assertEqual(escaped_file.get_size(), 7)
            escaped_file.close()

            # Unrelated non-$DATA attribute with non-UTF-8 name does not block
            # opening HFS "rsrc" stream.
            class _FakeRsrcTSKFile:
                """Fake pytsk3.File with non-UTF-8 non-DATA attr before HFS rsrc."""

                info = types.SimpleNamespace(
                    meta=types.SimpleNamespace(
                        size=10, type=pytsk3.TSK_FS_META_TYPE_REG
                    )
                )

                def __iter__(self):
                    return iter(
                        [
                            types.SimpleNamespace(
                                info=types.SimpleNamespace(
                                    name=b"\xff\xfe",
                                    type=pytsk3.TSK_FS_ATTR_TYPE_DEFAULT,
                                )
                            ),
                            types.SimpleNamespace(
                                info=types.SimpleNamespace(
                                    id=1,
                                    name=b"",
                                    size=4,
                                    type=pytsk3.TSK_FS_ATTR_TYPE_HFS_RSRC,
                                )
                            ),
                        ]
                    )

            rsrc_entry = types.SimpleNamespace(GetTSKFile=_FakeRsrcTSKFile)
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    GetFileEntryByPathSpec=lambda _path_spec: rsrc_entry
                )
            )
            rsrc_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK,
                data_stream="rsrc",
                location="/passwords.txt",
                parent=self._os_path_spec,
            )
            rsrc_file = tsk_file_io.TSKFile(self._resolver_context, rsrc_spec)
            rsrc_file.Open()
            self.assertEqual(rsrc_file.get_size(), 4)
            rsrc_file.close()
        finally:
            resolver.Resolver.OpenFileSystem = original_open_file_system

        # Negative current_offset raises OSError in read().
        open_file = tsk_file_io.TSKFile(self._resolver_context, valid_path_spec)
        open_file.Open()
        try:
            open_file._current_offset = -1
            with self.assertRaises(OSError):
                open_file.read(1)
        finally:
            open_file.close()

        # Chunked read error on a later chunk leaves _current_offset unchanged.
        chunk_file = tsk_file_io.TSKFile(self._resolver_context, valid_path_spec)
        chunk_file.Open()
        try:
            chunk_file._MAXIMUM_READ_CHUNK_SIZE = 4
            chunk_file.seek(2, os.SEEK_SET)
            original_tsk_file = chunk_file._tsk_file
            chunk_calls = [0]

            def _FailSecondReadRandom(offset, size, *args):
                chunk_calls[0] += 1
                if chunk_calls[0] == 2:
                    raise OSError("read_random failure")
                return original_tsk_file.read_random(offset, size, *args)

            chunk_file._tsk_file = types.SimpleNamespace(
                read_random=_FailSecondReadRandom
            )
            with self.assertRaises(OSError):
                chunk_file.read(10)
            self.assertEqual(chunk_file.get_offset(), 2)
        finally:
            chunk_file._tsk_file = original_tsk_file
            chunk_file.close()


if __name__ == "__main__":
    unittest.main()
