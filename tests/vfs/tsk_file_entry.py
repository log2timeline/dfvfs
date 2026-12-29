#!/usr/bin/env python3
"""Tests for the file entry implementation using the SleuthKit (TSK)."""

import gc
import os
import types
import unittest

import pytsk3

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import tsk_attribute
from dfvfs.vfs import tsk_file_entry
from dfvfs.vfs import tsk_file_system

from tests import test_lib as shared_test_lib


class _FakeIterableTSKFile:
    """Fake pytsk3.File for GetExtents and _GetAttributes."""

    def __init__(self, attributes):
        self._attributes = attributes
        self.info = types.SimpleNamespace(
            meta=types.SimpleNamespace(type=pytsk3.TSK_FS_META_TYPE_REG),
            fs_info=types.SimpleNamespace(ftype=pytsk3.TSK_FS_TYPE_NTFS),
        )

    def __iter__(self):
        return iter(self._attributes)


class _FakeDataAttribute:
    """Fake data attribute yielding runs."""

    def __init__(self, size, runs):
        self._runs = runs
        self.info = types.SimpleNamespace(
            name=None, type=pytsk3.TSK_FS_ATTR_TYPE_DEFAULT, size=size
        )

    def __iter__(self):
        return iter(self._runs)


class TSKFileEntryTestExt2(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on ext2."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 12
    _INODE_A_FILE = 13
    _INODE_A_LINK = 16
    _INODE_ANOTHER_FILE = 15

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = tsk_file_entry.TSKFileEntry(
            self._resolver_context, self._file_system, self._tsk_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 0)

        # No extended attributes are returned.
        # Also see: https://github.com/py4n6/pytsk/issues/79.

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 1000)
        self.assertEqual(stat_attribute.inode_number, 15)
        self.assertEqual(stat_attribute.mode, 0o664)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 1000)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "another_file")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 527360)
        self.assertEqual(extents[0].size, 1024)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )
        self.assertEqual(extents[0].offset, 166912)
        self.assertEqual(extents[0].size, 1024)

        # Inline fast symbolic link has no on-disk extents.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(len(file_entry.GetExtents()), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

        # Relative symlink opened by inode only (no location) exposes its raw
        # target via .link and returns None from GetLinkedFileEntry instead of
        # resolving relative to root.
        inode_link_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            parent=self._raw_path_spec,
        )
        inode_link_entry = self._file_system.GetFileEntryByPathSpec(inode_link_spec)
        self.assertIsNotNone(inode_link_entry)
        inode_link_entry._link = "passwords.txt"
        self.assertEqual(inode_link_entry.link, "passwords.txt")
        self.assertIsNone(inode_link_entry.GetLinkedFileEntry())

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    # TODO: add tests for GetTSKFile

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 5)

        # Note that passwords.txt~ is currently ignored by dfVFS, since
        # its directory entry has no pytsk3.TSK_FS_META object.
        expected_sub_file_entry_names = [
            "a_directory",
            "a_link",
            "lost+found",
            "passwords.txt",
            "$OrphanFiles",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class TSKFileEntryTestFAT12(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on FAT-12."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 5
    _INODE_A_FILE = 582
    _INODE_ANOTHER_FILE = 584

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["fat12.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = tsk_file_entry.TSKFileEntry(
            self._resolver_context, self._file_system, self._tsk_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 0)

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 584)
        self.assertEqual(stat_attribute.mode, 0o777)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 0)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "another_file")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    # TODO: add tests for GetExtents

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()

    # TODO: add tests for GetLinkedFileEntry

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    # TODO: add tests for GetTSKFile

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 7)

        # Note that passwords.txt~ is currently ignored by dfVFS, since
        # its directory entry has no pytsk3.TSK_FS_META object.
        expected_sub_file_entry_names = [
            "$FAT1",
            "$FAT2",
            "$MBR",
            "$OrphanFiles",
            "FAT12_TEST  (Volume Label Entry)",
            "a_directory",
            "passwords.txt",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class TSKFileEntryTestHFSPlus(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on HFS+."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 18
    _INODE_A_FILE = 19
    _INODE_A_LINK = 22
    _INODE_ANOTHER_FILE = 21

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["hfsplus.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = tsk_file_entry.TSKFileEntry(
            self._resolver_context, self._file_system, self._tsk_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 1)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(test_attribute, tsk_attribute.TSKExtendedAttribute)
        self.assertEqual(test_attribute.name, "myxattr")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"My extended attribute")

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 2)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 20)
        self.assertEqual(stat_attribute.inode_number, 21)
        self.assertEqual(stat_attribute.mode, 0o644)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 501)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "another_file")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 1130496)
        self.assertEqual(extents[0].size, 4096)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_SYMBOLIC_LINK)
        self.assertEqual(extents[0].offset, 1134592)
        self.assertEqual(extents[0].size, 4096)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject(data_stream_name="rsrc")
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 17)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

        # Relative symlink opened by inode only (no location) exposes its raw
        # target via .link and returns None from GetLinkedFileEntry instead of
        # resolving relative to root.
        inode_link_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            parent=self._raw_path_spec,
        )
        inode_link_entry = self._file_system.GetFileEntryByPathSpec(inode_link_spec)
        self.assertIsNotNone(inode_link_entry)
        inode_link_entry._link = "passwords.txt"
        self.assertEqual(inode_link_entry.link, "passwords.txt")
        self.assertIsNone(inode_link_entry.GetLinkedFileEntry())

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    # TODO: add tests for GetTSKFile

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 11)

        expected_sub_file_entry_names = [
            "$ExtentsFile",
            "$CatalogFile",
            "$BadBlockFile",
            "$AllocationFile",
            "$AttributesFile",
            ".fseventsd",
            ".HFS+ Private Directory Data\r",
            "a_directory",
            "a_link",
            "passwords.txt",
            "^^^^HFS+ Private Data",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 3)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 2)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, ["", "rsrc"])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("rsrc")
        self.assertIsNotNone(data_stream)


class TSKFileEntryTestISO9660(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on ISO9660."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 1
    _INODE_A_FILE = 5
    _INODE_ANOTHER_FILE = 4

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["iso9660.raw"])
        self._SkipIfPathNotExists(test_path)

        self.test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self.test_os_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = tsk_file_entry.TSKFileEntry(
            self._resolver_context, self._file_system, self._tsk_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/A_DIRECTORY/A_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 0)

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 4)
        self.assertEqual(stat_attribute.mode, 0)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 0)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "ANOTHER_FILE")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 55296)
        self.assertEqual(extents[0].size, 2048)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_DIRECTORY,
            location="/A_DIRECTORY",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )
        self.assertEqual(extents[0].offset, 49152)
        self.assertEqual(extents[0].size, 2048)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/A_DIRECTORY",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/A_DIRECTORY/A_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNone(linked_file_entry)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "A_DIRECTORY")

    # TODO: add tests for GetTSKFile

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/A_DIRECTORY",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self.test_os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self.test_os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 4)

        expected_sub_file_entry_names = [
            "A_DIRECTORY",
            "LOST_FOUND",
            "PASSWORDS.TXT",
            "$OrphanFiles",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/A_DIRECTORY",
            parent=self.test_os_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/A_DIRECTORY/ANOTHER_FILE",
            parent=self.test_os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class TSKFileEntryTestNTFS(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on NTFS."""

    # pylint: disable=protected-access

    _MFT_ENTRY_A_DIRECTORY = 64
    _MFT_ENTRY_A_FILE = 65
    _MFT_ENTRY_ANOTHER_FILE = 67
    _MFT_ENTRY_PASSWORDS_TXT = 66

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ntfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 4)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(
            test_attribute, tsk_attribute.TSKStandardInformationNTFSAttribute
        )
        self.assertEqual(test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_SI)
        self.assertEqual(
            test_attribute.type_indicator,
            definitions.ATTRIBUTE_TYPE_NTFS_STANDARD_INFORMATION,
        )

        test_attribute = file_entry._attributes[1]
        self.assertIsInstance(test_attribute, tsk_attribute.TSKFileNameNTFSAttribute)
        self.assertEqual(
            test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_FNAME
        )
        self.assertEqual(
            test_attribute.type_indicator, definitions.ATTRIBUTE_TYPE_NTFS_FILE_NAME
        )
        self.assertEqual(test_attribute.name, "a_file")

        test_attribute = file_entry._attributes[2]
        self.assertIsInstance(
            test_attribute, tsk_attribute.TSKSecurityDescriptorNTFSAttribute
        )
        self.assertEqual(
            test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_SEC
        )
        self.assertEqual(
            test_attribute.type_indicator,
            definitions.ATTRIBUTE_TYPE_NTFS_SECURITY_DESCRIPTOR,
        )

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 2)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 67)
        self.assertEqual(stat_attribute.mode, 0o777)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 48)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "a_file")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 53)

    def testAttributes(self):
        """Tests the number_of_attributes property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_attributes, 4)

    def testDataStream(self):
        """Tests the number_of_data_streams and data_streams properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 2)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        expected_data_stream_names = sorted(["", "$Info"])
        self.assertEqual(sorted(data_stream_names), expected_data_stream_names)

    def testGetDataStream(self):
        """Tests the retrieve data stream functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, "")

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("$Info")
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, "$Info")

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 823296)
        self.assertEqual(extents[0].size, 131072)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

        # Root directory has a non-resident $INDEX_ALLOCATION ($I30) attribute.
        root_entry = self._file_system.GetRootFileEntry()
        self.assertIsNotNone(root_entry)
        extents = root_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )
        self.assertEqual(extents[0].offset, 544768)
        self.assertEqual(extents[0].size, 4096)

    def testGetFileObjectPathSpec(self):
        """Tests the path specification used by the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        original_comparable = file_entry.path_spec.comparable

        opened_path_specs = []
        original_function = resolver.Resolver.__dict__["OpenFileObject"]

        def OpenFileObject(cls, path_spec_object, resolver_context=None):
            """Records the path specification and opens the file object."""
            opened_path_specs.append(path_spec_object)
            return original_function.__func__(
                cls, path_spec_object, resolver_context=resolver_context
            )

        resolver.Resolver.OpenFileObject = classmethod(OpenFileObject)
        try:
            # The default data stream does not need a copy of the path specification.
            file_object = file_entry.GetFileObject()
            self.assertIsNotNone(file_object)
            self.assertIs(opened_path_specs[0], file_entry.path_spec)
            number_of_calls = len(opened_path_specs)

            # A named data stream is opened using a shallow copy.
            file_object = file_entry.GetFileObject(data_stream_name="$Info")
            self.assertIsNotNone(file_object)
            self.assertIsNot(opened_path_specs[number_of_calls], file_entry.path_spec)
            self.assertIs(
                opened_path_specs[number_of_calls].parent, file_entry.path_spec.parent
            )
            self.assertEqual(opened_path_specs[number_of_calls].data_stream, "$Info")
        finally:
            resolver.Resolver.OpenFileObject = original_function

        self.assertEqual(file_entry.path_spec.comparable, original_comparable)
        self.assertIsNone(getattr(file_entry.path_spec, "data_stream", None))

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=10,
            location="/$UpCase",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 131072)

        file_object = file_entry.GetFileObject(data_stream_name="$Info")
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 32)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._MFT_ENTRY_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()


class TSKFileEntryTestUfs1(shared_test_lib.BaseTestCase):
    """Tests the SleuthKit (TSK) file entry on ufs1."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 256
    _INODE_A_FILE = 257
    _INODE_A_LINK = 5
    _INODE_ANOTHER_FILE = 258

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ufs1.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=raw_path_spec,
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/",
            parent=self._tsk_partition_path_spec,
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = tsk_file_entry.TSKFileEntry(
            self._resolver_context, self._file_system, self._tsk_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 0)

        # No extended attributes are returned.
        # Also see: https://github.com/py4n6/pytsk/issues/79.

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 258)
        self.assertEqual(stat_attribute.mode, 0o644)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 0)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _GetTimeValue

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testBackupTime(self):
        """Test the backup_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.backup_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testDeletionTime(self):
        """Test the deletion_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.deletion_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "another_file")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 4169728)
        self.assertEqual(extents[0].size, 4096)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )
        self.assertEqual(extents[0].offset, 4161536)
        self.assertEqual(extents[0].size, 4096)

        # Inline fast symbolic link has no on-disk extents.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(len(file_entry.GetExtents()), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        with self.assertRaises(errors.BackEndError):
            file_entry.GetFileObject()

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    # TODO: add tests for GetTSKFile

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 5)

        # Note that passwords.txt~ is currently ignored by dfVFS, since
        # its directory entry has no pytsk3.TSK_FS_META object.
        expected_sub_file_entry_names = [
            ".snap",
            "a_directory",
            "a_link",
            "passwords.txt",
            "$OrphanFiles",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_DIRECTORY,
            location="/a_directory",
            parent=self._tsk_partition_path_spec,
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
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._tsk_partition_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class TSKFileEntryParentInodeTest(shared_test_lib.BaseTestCase):
    """Tests that sub file entries open their parent by inode."""

    # pylint: disable=protected-access

    _TEST_FILES = ["ext2.raw", "fat12.raw", "hfsplus.raw", "ntfs.raw"]

    def _OpenFileSystem(self, resolver_context, test_file):
        """Opens a TSK file system.

        Args:
          resolver_context (Context): resolver context.
          test_file (str): name of the test file.

        Returns:
          TSKFileSystem: file system or None if the test file does not exist.
        """
        test_path = self._GetTestFilePath([test_file])
        if not os.path.exists(test_path):
            return None

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=raw_path_spec
        )

        file_system = tsk_file_system.TSKFileSystem(resolver_context, tsk_path_spec)
        file_system.Open()
        return file_system

    def _WalkFileEntries(self, file_entry):
        """Walks a file entry tree.

        Args:
          file_entry (TSKFileEntry): file entry.

        Yields:
          tuple[TSKFileEntry, TSKFileEntry]: file entry and its parent file entry
              as enumerated.
        """
        for sub_file_entry in file_entry.sub_file_entries:
            yield file_entry, sub_file_entry
            yield from self._WalkFileEntries(sub_file_entry)

    def testGetParentFileEntry(self):
        """Tests GetParentFileEntry opens the parent by inode."""
        for test_file in self._TEST_FILES:
            resolver_context = context.Context()
            file_system = self._OpenFileSystem(resolver_context, test_file)
            if not file_system:
                continue

            try:
                root_file_entry = file_system.GetRootFileEntry()

                walked_entries = list(self._WalkFileEntries(root_file_entry))
                self.assertNotEqual(len(walked_entries), 0, test_file)

                calls = []
                original_function = file_system.GetTSKFileByPathSpec

                def RecordingFunction(path_spec, original=original_function):
                    # pylint: disable=cell-var-from-loop
                    calls.append(path_spec)
                    return original(path_spec)

                setattr(file_system, "GetTSKFileByPathSpec", RecordingFunction)

                for expected_parent, file_entry in walked_entries:
                    del calls[:]
                    name = f"{test_file:s}: {file_entry.path_spec.location:s}"

                    parent_file_entry = file_entry.GetParentFileEntry()
                    self.assertIsNotNone(parent_file_entry, name)

                    # The parent must have been opened by inode, not by location.
                    self.assertEqual(len(calls), 1, name)
                    self.assertIsNotNone(calls[0].inode, name)

                    self.assertEqual(
                        parent_file_entry._tsk_file.info.meta.addr,
                        expected_parent._tsk_file.info.meta.addr,
                        name,
                    )
                    self.assertEqual(
                        parent_file_entry.path_spec.location,
                        expected_parent.path_spec.location,
                        name,
                    )
                    self.assertEqual(parent_file_entry.name, expected_parent.name, name)
                    self.assertEqual(
                        parent_file_entry.IsRoot(), expected_parent.IsRoot(), name
                    )

            finally:
                resolver_context.Empty()


class TSKFileEntrySubFileEntriesTest(shared_test_lib.BaseTestCase):
    """Tests that sub file entries reuse the TSK file of the directory listing."""

    # pylint: disable=protected-access

    _TEST_FILES = ["ext2.raw", "fat12.raw", "hfsplus.raw", "ntfs.raw"]

    def _OpenFileSystem(self, resolver_context, test_file):
        """Opens a TSK file system.

        Args:
          resolver_context (Context): resolver context.
          test_file (str): name of the test file.

        Returns:
          TSKFileSystem: file system or None if the test file does not exist.
        """
        test_path = self._GetTestFilePath([test_file])
        if not os.path.exists(test_path):
            return None

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=raw_path_spec
        )

        file_system = tsk_file_system.TSKFileSystem(resolver_context, tsk_path_spec)
        file_system.Open()
        return file_system

    def _WalkFileEntries(self, file_entry):
        """Walks a file entry tree.

        Args:
          file_entry (TSKFileEntry): file entry.

        Yields:
          TSKFileEntry: file entries of the tree below the file entry.
        """
        for sub_file_entry in file_entry.sub_file_entries:
            yield sub_file_entry
            yield from self._WalkFileEntries(sub_file_entry)

    def testSubFileEntriesDoNotReopenFiles(self):
        """Tests sub file entries are created without opening the files again."""
        for test_file in self._TEST_FILES:
            resolver_context = context.Context()
            file_system = self._OpenFileSystem(resolver_context, test_file)
            if not file_system:
                continue

            try:
                root_file_entry = file_system.GetRootFileEntry()

                calls = []
                original_function = file_system.GetTSKFileByPathSpec

                def CountingFunction(path_spec, original=original_function):
                    # pylint: disable=cell-var-from-loop
                    calls.append(path_spec)
                    return original(path_spec)

                setattr(file_system, "GetTSKFileByPathSpec", CountingFunction)

                sub_file_entries = list(root_file_entry.sub_file_entries)
                self.assertNotEqual(len(sub_file_entries), 0, test_file)
                self.assertEqual(len(calls), 0, test_file)

            finally:
                resolver_context.Empty()

    def testSubFileEntriesMatchOpenedFileEntries(self):
        """Tests sub file entries are identical to separately opened file entries."""
        for test_file in self._TEST_FILES:
            resolver_context = context.Context()
            file_system = self._OpenFileSystem(resolver_context, test_file)
            if not file_system:
                continue

            try:
                root_file_entry = file_system.GetRootFileEntry()

                # Keep all file entries alive after their directories have been
                # fully enumerated to test the lifetime of the TSK files.
                file_entries = list(self._WalkFileEntries(root_file_entry))
                gc.collect()

                self.assertNotEqual(len(file_entries), 0, test_file)

                for file_entry in file_entries:
                    expected = tsk_file_entry.TSKFileEntry(
                        resolver_context,
                        file_system,
                        file_entry.path_spec,
                        tsk_file=file_system.GetTSKFileByPathSpec(file_entry.path_spec),
                    )
                    name = f"{test_file:s}: {file_entry.path_spec.location:s}"

                    self.assertEqual(file_entry.name, expected.name, name)
                    self.assertEqual(file_entry.entry_type, expected.entry_type, name)
                    self.assertEqual(file_entry.size, expected.size, name)
                    self.assertEqual(
                        file_entry._tsk_file.info.meta.addr,
                        expected._tsk_file.info.meta.addr,
                        name,
                    )
                    self.assertEqual(
                        file_entry.modification_time, expected.modification_time, name
                    )
                    self.assertEqual(
                        [data_stream.name for data_stream in file_entry.data_streams],
                        [data_stream.name for data_stream in expected.data_streams],
                        name,
                    )
                    self.assertEqual(
                        [
                            attribute.attribute_type
                            for attribute in file_entry.attributes
                        ],
                        [attribute.attribute_type for attribute in expected.attributes],
                        name,
                    )

            finally:
                resolver_context.Empty()

    def testEdgeCasesAndSyntheticMetaTypes(self):
        """Tests TSKFileEntry synthetic meta types, errors, extents, and UTF-8
        errors."""
        resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=os_path_spec
        )
        tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=raw_path_spec
        )
        file_system = tsk_file_system.TSKFileSystem(resolver_context, tsk_path_spec)
        file_system.Open()
        try:
            # Missing TSK file raises BackEndError.
            none_file_system = types.SimpleNamespace(
                GetTSKFileByPathSpec=lambda _path_spec: None
            )
            with self.assertRaises(errors.BackEndError):
                tsk_file_entry.TSKFileEntry(
                    resolver_context, none_file_system, tsk_path_spec
                )

            # Special meta types: CHR, BLK, FIFO, SOCK.
            for meta_type, expected_type in (
                (
                    pytsk3.TSK_FS_META_TYPE_CHR,
                    definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE,
                ),
                (
                    pytsk3.TSK_FS_META_TYPE_BLK,
                    definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE,
                ),
                (pytsk3.TSK_FS_META_TYPE_FIFO, definitions.FILE_ENTRY_TYPE_PIPE),
                (pytsk3.TSK_FS_META_TYPE_SOCK, definitions.FILE_ENTRY_TYPE_SOCKET),
            ):
                fake_tsk_file = types.SimpleNamespace(
                    info=types.SimpleNamespace(
                        meta=types.SimpleNamespace(type=meta_type),
                        fs_info=types.SimpleNamespace(ftype=pytsk3.TSK_FS_TYPE_EXT4),
                    )
                )
                entry = tsk_file_entry.TSKFileEntry(
                    resolver_context, file_system, tsk_path_spec, tsk_file=fake_tsk_file
                )
                self.assertEqual(entry.entry_type, expected_type)

            # Non-UTF8 link and name raise BackEndError; ext4 crtime == 0 -> None.
            test_tsk_file = types.SimpleNamespace(
                info=types.SimpleNamespace(
                    meta=types.SimpleNamespace(
                        type=pytsk3.TSK_FS_META_TYPE_LNK,
                        link=b"\xff\xfe",
                        crtime=0,
                    ),
                    name=types.SimpleNamespace(name=b"\xff\xfe"),
                    fs_info=types.SimpleNamespace(ftype=pytsk3.TSK_FS_TYPE_EXT4),
                )
            )
            test_file_entry = tsk_file_entry.TSKFileEntry(
                resolver_context, file_system, tsk_path_spec, tsk_file=test_tsk_file
            )
            with self.assertRaises(errors.BackEndError):
                test_file_entry._GetLink()
            with self.assertRaises(errors.BackEndError):
                _ = test_file_entry.name
            self.assertIsNone(test_file_entry.creation_time)

            # GetExtents error conditions, sparse/oversized runs, None attr info.
            test_file_system = types.SimpleNamespace(
                IsExt=lambda: False,
                IsHFS=lambda: False,
                IsNTFS=lambda: True,
                GetFsInfo=lambda: types.SimpleNamespace(info=types.SimpleNamespace()),
            )
            entry_no_block_size = tsk_file_entry.TSKFileEntry(
                resolver_context,
                test_file_system,
                tsk_path_spec,
                tsk_file=_FakeIterableTSKFile(
                    [types.SimpleNamespace(info=None), _FakeDataAttribute(512, [])]
                ),
            )
            with self.assertRaises(errors.BackEndError):
                entry_no_block_size.GetExtents()

            block_size_file_system = types.SimpleNamespace(
                IsExt=lambda: False,
                IsHFS=lambda: False,
                IsNTFS=lambda: True,
                GetFsInfo=lambda: types.SimpleNamespace(
                    info=types.SimpleNamespace(block_size=512)
                ),
            )
            entry_no_size = tsk_file_entry.TSKFileEntry(
                resolver_context,
                block_size_file_system,
                tsk_path_spec,
                tsk_file=_FakeIterableTSKFile([_FakeDataAttribute(None, [])]),
            )
            with self.assertRaises(errors.BackEndError):
                entry_no_size.GetExtents()

            sparse_run = types.SimpleNamespace(
                flags=pytsk3.TSK_FS_ATTR_RUN_FLAG_SPARSE, addr=0, len=3
            )
            entry_sparse = tsk_file_entry.TSKFileEntry(
                resolver_context,
                block_size_file_system,
                tsk_path_spec,
                tsk_file=_FakeIterableTSKFile(
                    [
                        types.SimpleNamespace(info=None),
                        _FakeDataAttribute(512, [sparse_run]),
                    ]
                ),
            )
            extents = entry_sparse.GetExtents()
            self.assertEqual(len(extents), 1)
            self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_SPARSE)
            self.assertEqual(extents[0].size, 512)

            # _GetDataStreams skips non-regular files on non-NTFS and None-info attrs.
            hfs_file_system = types.SimpleNamespace(
                IsExt=lambda: False, IsHFS=lambda: True, IsNTFS=lambda: False
            )
            hfs_directory_file = _FakeIterableTSKFile(
                [types.SimpleNamespace(info=None)]
            )
            hfs_directory_file.info.meta.type = pytsk3.TSK_FS_META_TYPE_DIR
            hfs_directory_entry = tsk_file_entry.TSKFileEntry(
                resolver_context,
                hfs_file_system,
                tsk_path_spec,
                tsk_file=hfs_directory_file,
            )
            self.assertEqual(hfs_directory_entry._GetDataStreams(), [])

            # GetParentFileEntry with no location or None DirnamePath returns None.
            test_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK, inode=2, parent=raw_path_spec
            )
            test_file_entry = file_system.GetFileEntryByPathSpec(test_path_spec)
            self.assertIsNone(test_file_entry.GetParentFileEntry())

            # Root opened with inode + non-root location returns None for parent.
            root_with_loc = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TSK,
                    inode=2,
                    location="/foo",
                    parent=raw_path_spec,
                )
            )
            self.assertIsNotNone(root_with_loc)
            self.assertTrue(root_with_loc.IsRoot())
            self.assertEqual(root_with_loc.name, "")
            self.assertIsNone(root_with_loc.GetParentFileEntry())

            # Inode-only child -> GetParentFileEntry() returns root with name="".
            child_from_inode_root = next(test_file_entry.sub_file_entries)
            inode_parent = child_from_inode_root.GetParentFileEntry()
            self.assertIsNotNone(inode_parent)
            self.assertTrue(inode_parent.IsRoot())
            self.assertEqual(inode_parent.name, "")

            # Non-root _parent_inode takes precedence over parent_location == "/".
            non_root_dir_inode = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TSK,
                    location="/a_directory",
                    parent=raw_path_spec,
                )
            ).path_spec.inode
            if non_root_dir_inode is None:
                non_root_dir_inode = file_system.GetTSKFileByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_TSK,
                        location="/a_directory",
                        parent=raw_path_spec,
                    )
                ).info.meta.addr
            mixed_child = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TSK,
                    location="/passwords.txt",
                    parent=raw_path_spec,
                )
            )
            mixed_child._parent_inode = non_root_dir_inode
            mixed_parent = mixed_child.GetParentFileEntry()
            self.assertIsNotNone(mixed_parent)
            self.assertFalse(mixed_parent.IsRoot())

            none_directory_file_system = types.SimpleNamespace(
                DirnamePath=lambda _location: None
            )
            test_file_entry._is_root = False
            test_file_entry._file_system = none_directory_file_system
            test_file_entry.path_spec = tsk_path_spec
            test_file_entry._parent_inode = None
            self.assertIsNone(test_file_entry.GetParentFileEntry())

            # GetParentFileEntry returns None when parent lookup fails with OSError.
            def _RaiseMissingParent(_path_spec):
                """Raises OSError for a missing parent entry."""
                raise OSError("missing parent")

            failing_parent_fs = types.SimpleNamespace(
                DirnamePath=lambda _location: "/missing",
                GetRootInode=lambda: 2,
                GetTSKFileByPathSpec=_RaiseMissingParent,
                LOCATION_ROOT="/",
                PATH_SEPARATOR="/",
            )
            test_file_entry._file_system = failing_parent_fs
            test_file_entry._parent_inode = 999999
            self.assertIsNone(test_file_entry.GetParentFileEntry())

            # Relative symlink opened by inode only (location=None) preserves
            # the raw symlink target instead of dropping it to "".
            inode_link_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK,
                inode=16,
                parent=raw_path_spec,
            )
            fake_link_tsk = types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=types.SimpleNamespace(ftype=pytsk3.TSK_FS_TYPE_EXT2),
                    meta=types.SimpleNamespace(
                        type=pytsk3.TSK_FS_META_TYPE_LNK,
                        link=b"../target_file",
                    ),
                )
            )
            inode_link_entry = tsk_file_entry.TSKFileEntry(
                resolver_context,
                file_system,
                inode_link_spec,
                tsk_file=fake_link_tsk,
            )
            self.assertEqual(inode_link_entry.link, "../target_file")
            self.assertIsNone(inode_link_entry.GetLinkedFileEntry())

            # TSK filler runs map to EXTENT_TYPE_SPARSE and compressed attribute
            # runs map to EXTENT_TYPE_COMPRESSED.
            filler_flag = getattr(pytsk3, "TSK_FS_ATTR_RUN_FLAG_FILLER", 0x1)
            comp_flag = getattr(pytsk3, "TSK_FS_ATTR_COMP", 0x20)
            compressed_attr = _FakeDataAttribute(
                8192,
                [
                    types.SimpleNamespace(addr=0, len=1, flags=filler_flag),
                    types.SimpleNamespace(addr=10, len=1, flags=0),
                ],
            )
            compressed_attr.info.flags = comp_flag
            comp_entry = tsk_file_entry.TSKFileEntry(
                resolver_context,
                file_system,
                tsk_path_spec,
                tsk_file=_FakeIterableTSKFile([compressed_attr]),
            )
            comp_extents = comp_entry.GetExtents()
            self.assertEqual(len(comp_extents), 2)
            self.assertEqual(
                comp_extents[0].extent_type, definitions.EXTENT_TYPE_SPARSE
            )
            self.assertEqual(
                comp_extents[1].extent_type, definitions.EXTENT_TYPE_COMPRESSED
            )
        finally:
            resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
