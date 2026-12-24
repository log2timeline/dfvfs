#!/usr/bin/env python3
"""Tests for the file entry implementation using the CPIOArchiveFile."""

import stat
import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import cpio_file_entry
from dfvfs.vfs import cpio_file_system

from tests import test_lib as shared_test_lib


class CPIOFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the CPIO extracted file entry."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )

        self._file_system = cpio_file_system.CPIOFileSystem(
            self._resolver_context, self._cpio_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = cpio_file_entry.CPIOFileEntry(
            self._resolver_context, self._file_system, self._cpio_path_spec
        )

        self.assertIsNotNone(file_entry)

    # TODO: test _GetDirectory
    # TODO: test _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 1000)
        self.assertEqual(stat_attribute.inode_number, 45521)
        self.assertEqual(stat_attribute.mode, 0o664)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 1000)
        self.assertEqual(stat_attribute.size, 1247)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: test _GetSubFileEntries

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 1247)

    def testGetCPIOArchiveFileEntry(self):
        """Tests the GetCPIOArchiveFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        cpio_archive_file_entry = file_entry.GetCPIOArchiveFileEntry()
        self.assertIsNotNone(cpio_archive_file_entry)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)
        self.assertEqual(parent_file_entry.name, "")

    def testIsFunctions(self):
        """Test the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertTrue(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Test the sub file entries iteration functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 1)

        expected_sub_file_entry_names = ["syslog"]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

    def testDataStreams(self):
        """Test the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

    def testSpecialTypesAndEdgeCases(self):
        """Tests special CPIO entry types, _GetLink, and edge cases."""
        # Missing archive entry on non-virtual file entry raises BackEndError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/nonexistent",
            parent=self._os_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            cpio_file_entry.CPIOFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        # Synthetic CPIO archive file entry modes.
        for mode, expected_type in (
            (stat.S_IFLNK | 0o777, definitions.FILE_ENTRY_TYPE_LINK),
            (stat.S_IFCHR | 0o600, definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE),
            (stat.S_IFBLK | 0o600, definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE),
            (stat.S_IFIFO | 0o600, definitions.FILE_ENTRY_TYPE_PIPE),
            (stat.S_IFSOCK | 0o600, definitions.FILE_ENTRY_TYPE_SOCKET),
        ):
            archive_entry = types.SimpleNamespace(
                mode=mode, data_offset=0, data_size=6, path="special"
            )
            entry = cpio_file_entry.CPIOFileEntry(
                self._resolver_context,
                self._file_system,
                self._cpio_path_spec,
                cpio_archive_file_entry=archive_entry,
            )
            self.assertEqual(entry.entry_type, expected_type)
            self.assertIsNone(entry._GetDirectory())

            if mode == (stat.S_IFLNK | 0o777):
                cpio_file = self._file_system.GetCPIOArchiveFile()
                setattr(cpio_file, "ReadDataAtOffset", lambda _offset, _size: b"target")
                try:
                    self.assertEqual(entry._GetLink(), "target")
                finally:
                    delattr(cpio_file, "ReadDataAtOffset")

                # Non-UTF-8 link target bytes decode safely with backslashreplace
                # instead of raising UnicodeDecodeError.
                entry._link = None
                setattr(
                    cpio_file,
                    "ReadDataAtOffset",
                    lambda _offset, _size: b"bad\xfftarget",
                )
                try:
                    self.assertEqual(entry._GetLink(), "bad\\xfftarget")
                finally:
                    delattr(cpio_file, "ReadDataAtOffset")

                # name uses normalized path_spec.location over raw archive path.
                normalized_entry = cpio_file_entry.CPIOFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_CPIO,
                        location="/normalized_name",
                        parent=self._os_path_spec,
                    ),
                    cpio_archive_file_entry=types.SimpleNamespace(
                        mode=stat.S_IFREG,
                        data_offset=0,
                        data_size=0,
                        path="./dir/../raw_name",
                    ),
                )
                self.assertEqual(normalized_entry.name, "normalized_name")

        # Virtual entry modification_time and root GetParentFileEntry.
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=self._os_path_spec
        )
        root_entry = cpio_file_entry.CPIOFileEntry(
            self._resolver_context,
            self._file_system,
            root_path_spec,
            is_root=True,
            is_virtual=True,
        )
        self.assertIsNone(root_entry.modification_time)
        self.assertIsNone(root_entry.GetParentFileEntry())

        # location=None for GetParentFileEntry.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )
        test_path_spec.location = None
        test_file_entry = cpio_file_entry.CPIOFileEntry(
            self._resolver_context,
            self._file_system,
            test_path_spec,
            is_virtual=True,
        )
        self.assertIsNone(test_file_entry.GetParentFileEntry())

        # Nested non-root parent lookup.
        nested_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog/child",
            parent=self._os_path_spec,
        )
        nested_entry = cpio_file_entry.CPIOFileEntry(
            self._resolver_context, self._file_system, nested_path_spec, is_virtual=True
        )
        parent = nested_entry.GetParentFileEntry()
        self.assertIsNotNone(parent)
        self.assertEqual(parent.name, "syslog")

        # Non-normalized "/." and "/syslog/sub/.." locations report normalized
        # names and parents instead of returning self or child entries.
        dot_root = self._file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_CPIO,
                location="/.",
                parent=self._os_path_spec,
            )
        )
        self.assertIsNotNone(dot_root)
        self.assertEqual(dot_root.name, "")
        self.assertIsNone(dot_root.GetParentFileEntry())

        dotdot_entry = self._file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_CPIO,
                location="/syslog/sub/..",
                parent=self._os_path_spec,
            )
        )
        self.assertIsNotNone(dotdot_entry)
        self.assertEqual(dotdot_entry.name, "syslog")
        dotdot_parent = dotdot_entry.GetParentFileEntry()
        self.assertIsNotNone(dotdot_parent)
        self.assertTrue(dotdot_parent.IsRoot())


if __name__ == "__main__":
    unittest.main()
