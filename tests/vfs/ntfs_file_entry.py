#!/usr/bin/env python3
"""Tests for the file entry implementation using pyfsntfs."""

import types
import unittest

import pyfsntfs

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import ntfs_attribute
from dfvfs.vfs import ntfs_file_entry
from dfvfs.vfs import ntfs_file_system

from tests import test_lib as shared_test_lib


class NTFSFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the NTFS file entry."""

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
        self._ntfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )

        self._file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context, self._file_system, self._ntfs_path_spec
        )

        self.assertIsNotNone(file_entry)

    # TODO: add tests for _GetAttributes

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\another_file",
            mft_entry=self._MFT_ENTRY_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.inode_number, 0x1000000000041)
        # TODO: requires changes to pyfsntfs
        self.assertIsNone(stat_attribute.number_of_links)
        self.assertEqual(stat_attribute.size, 53)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries
    # TODO: add tests for _IsLink

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testAttributes(self):
        """Test the attributes properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_attributes, 4)

        attributes = list(file_entry.attributes)
        attribute = attributes[0]

        self.assertEqual(
            attribute.type_indicator,
            definitions.ATTRIBUTE_TYPE_NTFS_STANDARD_INFORMATION,
        )

        self.assertIsNotNone(attribute.access_time)
        self.assertIsNotNone(attribute.creation_time)
        self.assertIsNotNone(attribute.modification_time)
        self.assertIsNotNone(attribute.entry_modification_time)

        date_time_string = attribute.modification_time.CopyToDateTimeStringISO8601()
        self.assertEqual(date_time_string, "2019-08-31T10:22:59.9581788+00:00")

        attribute = attributes[1]

        self.assertEqual(
            attribute.type_indicator, definitions.ATTRIBUTE_TYPE_NTFS_FILE_NAME
        )

        self.assertIsNotNone(attribute.access_time)
        self.assertIsNotNone(attribute.creation_time)
        self.assertIsNotNone(attribute.modification_time)
        self.assertIsNotNone(attribute.entry_modification_time)

        date_time_string = attribute.access_time.CopyToDateTimeStringISO8601()
        self.assertEqual(date_time_string, "2019-08-31T10:22:59.9567496+00:00")

        attribute = attributes[2]

        self.assertEqual(
            attribute.type_indicator,
            definitions.ATTRIBUTE_TYPE_NTFS_SECURITY_DESCRIPTOR,
        )

        security_descriptor = attribute.security_descriptor
        self.assertIsNotNone(security_descriptor)

        security_identifier = security_descriptor.owner
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-5-32-544")

        security_identifier = security_descriptor.group
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-5-32-544")

        access_control_list = security_descriptor.system_acl
        self.assertIsNone(access_control_list)

        access_control_list = security_descriptor.discretionary_acl
        self.assertIsNotNone(access_control_list)
        self.assertEqual(access_control_list.number_of_entries, 1)

        access_control_entry = access_control_list.get_entry(0)
        self.assertIsNotNone(access_control_entry)

        self.assertEqual(access_control_entry.type, 0)
        self.assertEqual(access_control_entry.flags, 3)
        self.assertEqual(access_control_entry.access_mask, 0x1F01FF)

        security_identifier = access_control_entry.security_identifier
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-1-0")

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDataStream(self):
        """Tests the data streams properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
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

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

    def testNameAliases(self):
        """Test the name_aliases property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name_aliases, [])

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 116)

    def testSubFileEntries(self):
        """Test the sub file entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 14)

        expected_sub_file_entry_names = [
            "$AttrDef",
            "$BadClus",
            "$Bitmap",
            "$Boot",
            "$Extend",
            "$LogFile",
            "$MFT",
            "$MFTMirr",
            "$Secure",
            "$UpCase",
            "$Volume",
            "a_directory",
            "a_link",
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
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObjectPathSpec(self):
        """Tests the path specification used by the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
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

        # Opening a FileEntry from an ADS-bearing path spec: GetFileObject("")
        # returns the default stream, while GetFileObjectByPathSpec preserves ADS.
        ads_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            data_stream="$Info",
            location="\\$UpCase",
            mft_entry=10,
            parent=self._raw_path_spec,
        )
        ads_entry = self._file_system.GetFileEntryByPathSpec(ads_path_spec)
        self.assertIsNotNone(ads_entry)
        self.assertEqual(ads_entry.GetFileObject("").get_size(), 131072)
        self.assertEqual(
            self._file_system.GetFileObjectByPathSpec(ads_path_spec).get_size(), 32
        )
        # Missing named ADS returns None instead of raising BackEndError.
        self.assertIsNone(ads_entry.GetFileObject(data_stream_name="NONEXISTENT"))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNone(file_object)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""

        # TODO: need a test image with a link to test.

    # TODO: add tests for GetNTFSFileEntry

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    # TODO: add tests for GetSecurityDescriptor

    def testIsAllocated(self):
        """Test the IsAllocated function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

    def testIsDevice(self):
        """Test the IsDevice function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

    def testIsDirectory(self):
        """Test the IsDirectory function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDirectory())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())

    def testIsFile(self):
        """Test the IsFile function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsFile())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsFile())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsFile())

    def testIsLink(self):
        """Test the IsLink function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

    def testIsPipe(self):
        """Test the IsPipe function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

    def testIsRoot(self):
        """Test the IsRoot function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsRoot())

    def testIsSocket(self):
        """Test the IsSocket functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

    def testIsVirtual(self):
        """Test the IsVirtual functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsVirtual())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory",
            mft_entry=self._MFT_ENTRY_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsVirtual())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsVirtual())

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\another_file",
            mft_entry=self._MFT_ENTRY_ANOTHER_FILE,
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
            definitions.TYPE_INDICATOR_NTFS,
            location="\\$UpCase",
            mft_entry=10,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("$Info")
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, "$Info")

    def testGetSecurityDescriptor(self):
        """Tests the GetSecurityDescriptor function."""
        # pylint: disable=no-member

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\a_file",
            mft_entry=self._MFT_ENTRY_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        security_descriptor = file_entry.GetSecurityDescriptor()
        self.assertIsNotNone(security_descriptor)

        security_identifier = security_descriptor.owner
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-5-32-544")

        security_identifier = security_descriptor.group
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-5-32-544")

        access_control_list = security_descriptor.system_acl
        self.assertIsNone(access_control_list)

        access_control_list = security_descriptor.discretionary_acl
        self.assertIsNotNone(access_control_list)
        self.assertEqual(access_control_list.number_of_entries, 1)

        access_control_entry = access_control_list.get_entry(0)
        self.assertIsNotNone(access_control_entry)

        self.assertEqual(access_control_entry.type, 0)
        self.assertEqual(access_control_entry.flags, 3)
        self.assertEqual(access_control_entry.access_mask, 0x1F01FF)

        security_identifier = access_control_entry.security_identifier
        self.assertIsNotNone(security_identifier)
        self.assertEqual(security_identifier.string, "S-1-1-0")

    def testEdgeCasesAndSyntheticBranches(self):
        """Tests NTFSFileEntry edge cases, synthetic attributes, and errors."""
        # Missing pyfsntfs file entry raises BackEndError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\missing.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            ntfs_file_entry.NTFSFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        # Synthetic device entry with \\??\\ link prefix, None timestamps,
        # sparse extent, None parent file reference, and missing default stream.
        extents_data = [(0, 4096, 0x1)]
        fake_ntfs_link = types.SimpleNamespace(
            symbolic_link_target="\\??\\C:\\target",
            file_attribute_flags=None,
            has_directory_entries_index=lambda: False,
            has_default_data_stream=lambda: False,
            get_access_time_as_integer=lambda: None,
            get_entry_modification_time_as_integer=lambda: None,
            get_creation_time_as_integer=lambda: None,
            get_modification_time_as_integer=lambda: None,
            get_name=lambda: "link_name",
            get_parent_file_reference=lambda: None,
            number_of_extents=1,
            get_extent=extents_data.__getitem__,
        )
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            parent=self._raw_path_spec,
        )
        link_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fsntfs_file_entry=fake_ntfs_link,
        )
        self.assertEqual(link_entry.entry_type, definitions.FILE_ENTRY_TYPE_LINK)
        self.assertEqual(link_entry._GetLink(), "C:\\target")
        self.assertFalse(link_entry._IsDevice(None))
        self.assertIsNone(link_entry.access_time)
        self.assertIsNone(link_entry.change_time)
        self.assertIsNone(link_entry.creation_time)
        self.assertIsNone(link_entry.modification_time)
        self.assertEqual(link_entry.name, "link_name")
        self.assertEqual(
            link_entry.GetExtents()[0].extent_type, definitions.EXTENT_TYPE_SPARSE
        )
        self.assertIsNone(link_entry.GetFileObject())
        self.assertIsNone(link_entry.GetLinkedFileEntry())
        link_parent = link_entry.GetParentFileEntry()
        self.assertIsNotNone(link_parent)
        self.assertTrue(link_parent.IsRoot())

        # Entry opened by mft_entry only with None parent reference returns None.
        mft_only_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_entry=self._MFT_ENTRY_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        mft_only_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            mft_only_spec,
            fsntfs_file_entry=fake_ntfs_link,
        )
        self.assertIsNone(mft_only_entry.GetParentFileEntry())

        # Hard-linked entry opened by location without mft_attribute whose
        # primary parent_file_reference is root (MFT 5) resolves its parent by
        # location (\a_directory) instead of jumping to the volume root.
        hardlink_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\another_file",
            parent=self._raw_path_spec,
        )
        fake_hardlink = types.SimpleNamespace(
            symbolic_link_target=None,
            file_attribute_flags=0,
            has_directory_entries_index=lambda: False,
            get_parent_file_reference=lambda: 5,
        )
        hardlink_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            hardlink_path_spec,
            fsntfs_file_entry=fake_hardlink,
        )
        hardlink_parent = hardlink_entry.GetParentFileEntry()
        self.assertIsNotNone(hardlink_parent)
        self.assertFalse(hardlink_parent.IsRoot())
        self.assertEqual(hardlink_parent.name, "a_directory")
        self.assertEqual(hardlink_parent.path_spec.location, "\\a_directory")
        self.assertIsNone(hardlink_parent.path_spec.mft_entry)

        # Symlink pointing to an existing NTFS file resolves to that entry.
        fake_ntfs_real_link = types.SimpleNamespace(
            symbolic_link_target="\\a_directory\\another_file",
            file_attribute_flags=0,
            has_directory_entries_index=lambda: False,
        )
        real_link_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fsntfs_file_entry=fake_ntfs_real_link,
        )
        linked_entry = real_link_entry.GetLinkedFileEntry()
        self.assertIsNotNone(linked_entry)
        self.assertEqual(linked_entry.name, "another_file")

        # Synthetic device entry (no link, not directory, DEVICE flag set).
        fake_ntfs_device = types.SimpleNamespace(
            symbolic_link_target=None,
            file_attribute_flags=pyfsntfs.file_attribute_flags.DEVICE,
            has_directory_entries_index=lambda: False,
            security_descriptor_data=None,
        )
        device_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fsntfs_file_entry=fake_ntfs_device,
        )
        self.assertEqual(device_entry.entry_type, definitions.FILE_ENTRY_TYPE_DEVICE)

        # Non-symlink GetLinkedFileEntry returns None; missing security descriptor
        # returns None.
        self.assertIsNone(device_entry.GetLinkedFileEntry())
        self.assertIsNone(device_entry.GetSecurityDescriptor())

        # Relative symlink target resolves against the entry's parent directory.
        subdir_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\rel_link",
            parent=self._raw_path_spec,
        )
        fake_ntfs_rel_link = types.SimpleNamespace(
            symbolic_link_target="another_file",
            file_attribute_flags=0,
            has_directory_entries_index=lambda: False,
        )
        rel_link_entry = ntfs_file_entry.NTFSFileEntry(
            self._resolver_context,
            self._file_system,
            subdir_path_spec,
            fsntfs_file_entry=fake_ntfs_rel_link,
        )
        rel_linked = rel_link_entry.GetLinkedFileEntry()
        self.assertIsNotNone(rel_linked)
        self.assertEqual(rel_linked.name, "another_file")

        # Volume GUID, UNC, and NT device reparse targets are not resolved as
        # local or relative paths.
        for external_target in (
            "\\??\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\target",
            "\\\\?\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\target",
            "\\??\\UNC\\server\\share\\file.txt",
            "\\\\server\\share\\file.txt",
            "\\Device\\HarddiskVolume1\\passwords.txt",
            "\\??\\GLOBALROOT\\Device\\HarddiskVolume1\\passwords.txt",
            "\\??\\GLOBAL??\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\target",
        ):
            fake_external = types.SimpleNamespace(
                symbolic_link_target=external_target,
                file_attribute_flags=0,
                has_directory_entries_index=lambda: False,
            )
            ext_entry = ntfs_file_entry.NTFSFileEntry(
                self._resolver_context,
                self._file_system,
                subdir_path_spec,
                fsntfs_file_entry=fake_external,
            )
            self.assertIsNone(ext_entry.GetLinkedFileEntry())

        # Empty SecurityDescriptorNTFSAttribute and None timestamps return None.
        empty_sec = ntfs_attribute.SecurityDescriptorNTFSAttribute(
            types.SimpleNamespace(data=b"")
        )
        self.assertIsNone(empty_sec.security_descriptor)

        none_ts_backend = types.SimpleNamespace(
            get_access_time_as_integer=lambda: None,
            get_creation_time_as_integer=lambda: None,
            get_entry_modification_time_as_integer=lambda: None,
            get_modification_time_as_integer=lambda: None,
        )
        for attr_cls in (
            ntfs_attribute.FileNameNTFSAttribute,
            ntfs_attribute.StandardInformationNTFSAttribute,
        ):
            attr = attr_cls(none_ts_backend)
            self.assertIsNone(attr.access_time)
            self.assertIsNone(attr.creation_time)
            self.assertIsNone(attr.entry_modification_time)
            self.assertIsNone(attr.modification_time)


class TestFileNameAttribute:
    """NTFS $FILE_NAME attribute for testing."""

    def __init__(self, name, name_space, parent_file_reference):
        """Initializes a $FILE_NAME attribute."""
        super().__init__()
        self.attribute_type = 0x00000030
        self.name = name
        self.name_space = name_space
        self.parent_file_reference = parent_file_reference


class TestFsNTFSFileEntry:
    """File entry of pyfsntfs for testing."""

    def __init__(self, attributes):
        """Initializes a file entry."""
        super().__init__()
        self.attributes = attributes

    def get_attribute(self, attribute_index):  # pylint: disable=invalid-name
        """Retrieves a specific attribute."""
        return self.attributes[attribute_index]


class NTFSFileEntryWithShortNamesTest(shared_test_lib.BaseTestCase):
    """Tests the NTFS file entry with short (8.3) names."""

    # pylint: disable=protected-access

    _MFT_ENTRY_PASSWORDS_TXT = 66

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ntfs-short_names.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._ntfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )

        self._file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def _GetFileEntryByLocation(self, location):
        """Retrieves a file entry by location.

        Args:
          location (str): location of the file entry.

        Returns:
          NTFSFileEntry: file entry.
        """
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location=location,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        return file_entry

    def testName(self):
        """Test the name property."""
        file_entry = self._GetFileEntryByLocation("\\a_directory")
        self.assertEqual(file_entry.name, "a_directory")

        file_entry = self._GetFileEntryByLocation("\\A_DIRE~1")
        self.assertEqual(file_entry.name, "A_DIRE~1")

    def testNameAliases(self):
        """Test the name_aliases property."""
        file_entry = self._GetFileEntryByLocation("\\")
        self.assertEqual(file_entry.name_aliases, [])

        # A directory with a long name, where the long name is stored in the
        # $FILE_NAME attribute after the short name.
        file_entry = self._GetFileEntryByLocation("\\a_directory")
        self.assertEqual(file_entry.name_aliases, ["A_DIRE~1"])

        file_entry = self._GetFileEntryByLocation("\\A_DIRE~1")
        self.assertEqual(file_entry.name_aliases, ["a_directory"])

        # typos:ignore
        file_entry = self._GetFileEntryByLocation("\\A_DIRE~1\\ANOTHE~1")
        self.assertEqual(file_entry.name_aliases, ["another_file"])

        # A file with a name that has no short name.
        file_entry = self._GetFileEntryByLocation("\\a_directory\\a_file")
        self.assertEqual(file_entry.name_aliases, [])

        # A file with a long name and a hard link in the same directory, where
        # the name of the hard link is in the POSIX name space.
        file_entry = self._GetFileEntryByLocation("\\passwords.txt")
        self.assertEqual(file_entry.name_aliases, ["PASSWO~1.TXT"])

        file_entry = self._GetFileEntryByLocation("\\a_hard_link")
        self.assertEqual(file_entry.name_aliases, [])

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=3,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")
        self.assertEqual(file_entry.name_aliases, ["PASSWO~1.TXT"])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "PASSWO~1.TXT")
        self.assertEqual(file_entry.name_aliases, ["passwords.txt"])

    def testNameAliasesWithHardLinks(self):
        """Test the name_aliases property with hard links created by Windows."""
        file_entry = self._GetFileEntryByLocation("\\passwords.txt")

        # The attributes are: long and short name in directory 5, hard link with
        # a long name in directory 5, long and short name in directory 64.
        for number_of_attributes, expected_name_aliases in (
            (2, [["PASSWO~1.TXT"], ["passwords.txt"]]),
            (3, [[], [], []]),
            (5, [[], [], [], ["COPY~1.TXT"], ["copy of passwords.txt"]]),
        ):
            attributes = [
                TestFileNameAttribute("passwords.txt", 1, 5),
                TestFileNameAttribute("PASSWO~1.TXT", 2, 5),
                TestFileNameAttribute("a_hard_link", 1, 5),
                TestFileNameAttribute("copy of passwords.txt", 1, 64),
                TestFileNameAttribute("COPY~1.TXT", 2, 64),
            ][:number_of_attributes]

            name_aliases = []
            for attribute_index in range(number_of_attributes):
                file_entry._fsntfs_file_entry = TestFsNTFSFileEntry(attributes)
                file_entry.path_spec.mft_attribute = attribute_index
                name_aliases.append(file_entry.name_aliases)

            self.assertEqual(name_aliases, expected_name_aliases)

    def testSubFileEntries(self):
        """Test the sub file entries properties."""
        file_entry = self._GetFileEntryByLocation("\\")

        # Note that the short names are not considered separate sub file entries.
        expected_sub_file_entry_names = [
            "$AttrDef",
            "$BadClus",
            "$Bitmap",
            "$Boot",
            "$Extend",
            "$LogFile",
            "$MFT",
            "$MFTMirr",
            "$Secure",
            "$UpCase",
            "$Volume",
            "a_directory",
            "a_hard_link",
            "a_link",
            "passwords.txt",
        ]

        sub_file_entry_names = [
            sub_file_entry.name for sub_file_entry in file_entry.sub_file_entries
        ]
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        file_entry = self._GetFileEntryByLocation("\\a_directory")

        sub_file_entry_names = [
            sub_file_entry.name for sub_file_entry in file_entry.sub_file_entries
        ]
        self.assertEqual(sorted(sub_file_entry_names), ["a_file", "another_file"])


if __name__ == "__main__":
    unittest.main()
