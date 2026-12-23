#!/usr/bin/env python3
"""Tests for the file entry implementation using pyfsext."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import ext_attribute
from dfvfs.vfs import ext_file_entry
from dfvfs.vfs import ext_file_system

from tests import test_lib as shared_test_lib


class EXTFileEntryTestWithEXT2(shared_test_lib.BaseTestCase):
    """Tests the EXT file entry on an ext2 image."""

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
        self._ext_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
        )

        self._file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = ext_file_entry.EXTFileEntry(
            self._resolver_context, self._file_system, self._ext_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 2)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(test_attribute, ext_attribute.EXTExtendedAttribute)
        self.assertEqual(test_attribute.name, "user.myxattr")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"My extended attribute")

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertIsNone(stat_attribute.device_number)
        self.assertEqual(stat_attribute.group_identifier, 1000)
        self.assertEqual(stat_attribute.inode_number, 15)
        self.assertEqual(stat_attribute.mode, 0o100664)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 1000)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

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

        # The symbolic link target is stored inline and has no extents.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

        # Inode-only path specification with a relative link target cannot be
        # resolved without a location and returns None.
        inode_only_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            parent=self._raw_path_spec,
        )
        inode_only_entry = self._file_system.GetFileEntryByPathSpec(inode_only_spec)
        self.assertIsNotNone(inode_only_entry)
        setattr(inode_only_entry, "_link", "relative_target")
        self.assertIsNone(inode_only_entry.GetLinkedFileEntry())

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 4)

        expected_sub_file_entry_names = [
            "a_directory",
            "a_link",
            "lost+found",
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)
        for sub_file_entry in file_entry.sub_file_entries:
            self.assertIsNone(sub_file_entry.path_spec.location)
            sub_file_object = sub_file_entry.GetFileObject()
            self.assertIsNotNone(sub_file_object)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)


class EXTFileEntryTestWithEXT4(shared_test_lib.BaseTestCase):
    """Tests the EXT file entry on an ext4 image."""

    # pylint: disable=protected-access

    _INODE_A_DIRECTORY = 12
    _INODE_A_FILE = 13
    _INODE_A_LINK = 16
    _INODE_ANOTHER_FILE = 15

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext4.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._ext_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
        )

        self._file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = ext_file_entry.EXTFileEntry(
            self._resolver_context, self._file_system, self._ext_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
        self.assertEqual(extents[0].offset, 1366016)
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
        self.assertEqual(extents[0].offset, 1361920)
        self.assertEqual(extents[0].size, 1024)

        # The symbolic link target is stored inline and has no extents.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

        # Inode-only path specification with a relative link target cannot be
        # resolved without a location and returns None.
        inode_only_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_LINK,
            parent=self._raw_path_spec,
        )
        inode_only_entry = self._file_system.GetFileEntryByPathSpec(inode_only_spec)
        self.assertIsNotNone(inode_only_entry)
        setattr(inode_only_entry, "_link", "relative_target")
        self.assertIsNone(inode_only_entry.GetLinkedFileEntry())

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 4)

        expected_sub_file_entry_names = [
            "a_directory",
            "a_link",
            "lost+found",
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)
        for sub_file_entry in file_entry.sub_file_entries:
            self.assertIsNone(sub_file_entry.path_spec.location)
            sub_file_object = sub_file_entry.GetFileObject()
            self.assertIsNotNone(sub_file_object)

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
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
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)

    def testEdgeCasesAndSyntheticBranches(self):
        """Tests EXTFileEntry error paths, deletion_time, sparse extents, and links."""
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/missing.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            ext_file_entry.EXTFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        extents_data = [(0, 4096, 0x1)]
        fake_ext = types.SimpleNamespace(
            name="f",
            file_mode=0x81A4,
            symbolic_link_target=None,
            get_creation_time_as_integer=lambda: 1000,
            get_deletion_time_as_integer=lambda: 123456,
            number_of_extents=1,
            get_extent=extents_data.__getitem__,
        )
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        entry = ext_file_entry.EXTFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fsext_file_entry=fake_ext,
        )
        self.assertIsNone(entry._GetDirectory())
        self.assertIsNotNone(entry.deletion_time)
        self.assertIsNone(entry.GetLinkedFileEntry())
        self.assertEqual(
            entry.GetExtents()[0].extent_type, definitions.EXTENT_TYPE_SPARSE
        )

        # Non-file/dir/link entry type returns [] from GetExtents.
        pipe_ext = types.SimpleNamespace(
            name="p",
            file_mode=0x11A4,
            get_creation_time_as_integer=lambda: None,
        )
        pipe_entry = ext_file_entry.EXTFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fsext_file_entry=pipe_ext,
        )
        self.assertEqual(pipe_entry.GetExtents(), [])

        # GetParentFileEntry on direct child of root returns root.
        real_entry = self._file_system.GetFileEntryByPathSpec(valid_path_spec)
        parent_entry = real_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_entry)
        self.assertTrue(parent_entry.IsRoot())


if __name__ == "__main__":
    unittest.main()
