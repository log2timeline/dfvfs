#!/usr/bin/env python3
"""Tests for the attribute implementation using pytsk3."""

import os
import types
import unittest

import pyfwnt
import pytsk3

from dfdatetime import interface as dfdatetime_interface

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import ntfs_file_system
from dfvfs.vfs import tsk_attribute
from dfvfs.vfs import tsk_file_system

from tests import test_lib as shared_test_lib


class TSKAttributeTest(shared_test_lib.BaseTestCase):
    """Tests the TSK attribute."""

    # pylint: disable=protected-access

    _INODE_A_FILE = 19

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
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        pytsk_attribute = next(file_entry._tsk_file)
        self.assertIsNotNone(pytsk_attribute)

        test_attribute = tsk_attribute.TSKAttribute(
            file_entry._tsk_file, pytsk_attribute
        )
        self.assertIsNotNone(test_attribute)

        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKAttribute(None, pytsk_attribute)

        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKAttribute(file_entry._tsk_file, None)


class TSKExtendedAttributeTest(shared_test_lib.BaseTestCase):
    """Tests the TSK extended attribute."""

    # pylint: disable=protected-access

    _INODE_A_FILE = 19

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
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._INODE_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        pytsk_attribute = next(file_entry._tsk_file)
        self.assertIsNotNone(pytsk_attribute)
        self.assertEqual(pytsk_attribute.info.name, b"myxattr")

        test_attribute = tsk_attribute.TSKExtendedAttribute(
            file_entry._tsk_file, pytsk_attribute
        )
        self.assertIsNotNone(test_attribute)

        # Exercise real pytsk3 extended attribute IO including EOF and size=0.
        data = test_attribute.read()
        self.assertEqual(len(data), test_attribute.get_size())
        self.assertEqual(test_attribute.read(), b"")
        self.assertEqual(test_attribute.read(0), b"")
        test_attribute.seek(0, os.SEEK_END)
        self.assertEqual(test_attribute.read(), b"")
        test_attribute.seek(0, os.SEEK_SET)
        self.assertEqual(test_attribute.read(-1), data)

        # Chunked read succeeds across multiple chunks and preserves offset on error.
        test_attribute._MAXIMUM_READ_CHUNK_SIZE = 4
        test_attribute.seek(0, os.SEEK_SET)
        self.assertEqual(test_attribute.read(), data)

        test_attribute.seek(2, os.SEEK_SET)
        original_tsk_file = test_attribute._tsk_file
        read_calls = [0]

        def _FailSecondChunk(offset, size, *args):
            read_calls[0] += 1
            if read_calls[0] == 2:
                raise OSError("chunk read failure")
            return original_tsk_file.read_random(offset, size, *args)

        test_attribute._tsk_file = types.SimpleNamespace(read_random=_FailSecondChunk)
        try:
            with self.assertRaises(OSError):
                test_attribute.read(10)
            self.assertEqual(test_attribute.get_offset(), 2)
        finally:
            test_attribute._tsk_file = original_tsk_file


class TSKNTFSAttributeTestCase(shared_test_lib.BaseTestCase):
    """Shared functionality for testing TSK NTFS attributes."""

    # pylint: disable=protected-access

    # Path segments of the test file.
    _TEST_FILE = ["ntfs.raw"]

    # MFT entry and location (without leading path segment separator) of
    # the test file entries.
    _TEST_FILE_ENTRIES = [
        (0, ["$MFT"]),
        (5, []),
        (9, ["$Secure"]),
        (64, ["a_directory"]),
        (65, ["a_directory", "a_file"]),
        (66, ["passwords.txt"]),
        (67, ["a_directory", "another_file"]),
    ]

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(self._TEST_FILE)
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )

        tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )
        self._tsk_file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, tsk_path_spec
        )
        self._tsk_file_system.Open()

        ntfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )
        self._ntfs_file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, ntfs_path_spec
        )
        self._ntfs_file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def _GetAccessControlListValues(self, access_control_list):
        """Retrieves comparable values of an access control list.

        Args:
          access_control_list (pyfwnt.access_control_list): access control list.

        Returns:
          list[tuple[int, int, int, str]]: type, flags, access mask and security
              identifier of the access control entries or None if not set.
        """
        if access_control_list is None:
            return None

        access_control_entries = []
        for entry_index in range(access_control_list.number_of_entries):
            access_control_entry = access_control_list.get_entry(entry_index)
            security_identifier = access_control_entry.security_identifier
            if security_identifier is not None:
                security_identifier = security_identifier.string

            access_control_entries.append(
                (
                    access_control_entry.type,
                    access_control_entry.flags,
                    access_control_entry.access_mask,
                    security_identifier,
                )
            )

        return access_control_entries

    def _GetComparableValue(self, value):
        """Retrieves a comparable value of an attribute property.

        Args:
          value (object): value of the attribute property.

        Returns:
          object: comparable value.
        """
        if isinstance(value, dfdatetime_interface.DateTimeValues):
            return value.timestamp

        if isinstance(value, pyfwnt.security_descriptor):
            return (
                value.owner.string,
                value.group.string,
                self._GetAccessControlListValues(value.discretionary_acl),
                self._GetAccessControlListValues(value.system_acl),
            )

        return value

    def _GetAttributes(self, mft_entry, path_segments, type_indicator):
        """Retrieves the TSK and NTFS back-end attributes of a file entry.

        Args:
          mft_entry (int): MFT entry of the file entry.
          path_segments (list[str]): path segments of the file entry.
          type_indicator (str): attribute type indicator.

        Returns:
          tuple[list[Attribute], list[Attribute]]: TSK and NTFS back-end
              attributes.
        """
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=mft_entry,
            location="/" + "/".join(path_segments),
            parent=self._raw_path_spec,
        )
        tsk_file_entry = self._tsk_file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(tsk_file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\" + "\\".join(path_segments),
            mft_entry=mft_entry,
            parent=self._raw_path_spec,
        )
        ntfs_file_entry = self._ntfs_file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(ntfs_file_entry)

        tsk_attributes = [
            attribute
            for attribute in tsk_file_entry.attributes
            if attribute.type_indicator == type_indicator
        ]
        ntfs_attributes = [
            attribute
            for attribute in ntfs_file_entry.attributes
            if attribute.type_indicator == type_indicator
        ]
        return tsk_attributes, ntfs_attributes

    def _TestAttributesMatchNTFSBackEnd(self, type_indicator, property_names):
        """Tests that the TSK attributes match the NTFS back-end attributes.

        Args:
          type_indicator (str): attribute type indicator.
          property_names (list[str]): names of the properties to compare.
        """
        for mft_entry, path_segments in self._TEST_FILE_ENTRIES:
            tsk_attributes, ntfs_attributes = self._GetAttributes(
                mft_entry, path_segments, type_indicator
            )
            self.assertEqual(len(tsk_attributes), len(ntfs_attributes))
            self.assertNotEqual(len(tsk_attributes), 0)

            for tsk_attribute_object, ntfs_attribute_object in zip(
                tsk_attributes, ntfs_attributes
            ):
                for property_name in property_names:
                    tsk_value = self._GetComparableValue(
                        getattr(tsk_attribute_object, property_name)
                    )
                    ntfs_value = self._GetComparableValue(
                        getattr(ntfs_attribute_object, property_name)
                    )
                    self.assertEqual(
                        tsk_value,
                        ntfs_value,
                        msg=f"MFT entry: {mft_entry:d} property: {property_name:s}",
                    )


class TSKFileNameNTFSAttributeTest(TSKNTFSAttributeTestCase):
    """Tests the TSK NTFS $FILE_NAME attribute."""

    _PROPERTY_NAMES = [
        "access_time",
        "creation_time",
        "entry_modification_time",
        "file_attribute_flags",
        "modification_time",
        "name",
        "name_space",
        "parent_file_reference",
    ]

    def testAttributeValues(self):
        """Tests the attribute values."""
        tsk_attributes, _ = self._GetAttributes(
            65, ["a_directory", "a_file"], definitions.ATTRIBUTE_TYPE_NTFS_FILE_NAME
        )
        self.assertEqual(len(tsk_attributes), 1)

        test_attribute = tsk_attributes[0]
        self.assertIsInstance(test_attribute, tsk_attribute.TSKFileNameNTFSAttribute)
        self.assertEqual(
            test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_FNAME
        )
        self.assertEqual(test_attribute.file_attribute_flags, 0x00000020)
        self.assertEqual(test_attribute.name, "a_file")
        self.assertEqual(test_attribute.name_space, 0)
        self.assertEqual(test_attribute.parent_file_reference, 0x1000000000040)

        date_time_string = test_attribute.creation_time.CopyToDateTimeStringISO8601()
        self.assertEqual(date_time_string, "2019-08-31T10:22:59.9567496+00:00")

    def testAttributesMatchNTFSBackEnd(self):
        """Tests that the attributes match the NTFS back-end."""
        self._TestAttributesMatchNTFSBackEnd(
            definitions.ATTRIBUTE_TYPE_NTFS_FILE_NAME, self._PROPERTY_NAMES
        )


class TSKObjectIdentifierNTFSAttributeTest(TSKNTFSAttributeTestCase):
    """Tests the TSK NTFS $OBJECT_ID attribute."""

    _TEST_FILE = ["ntfs_object_id.raw"]

    _TEST_FILE_ENTRIES = [(65, ["a_directory", "a_file"])]

    _PROPERTY_NAMES = ["droid_file_identifier"]

    def testAttributeValues(self):
        """Tests the attribute values."""
        tsk_attributes, _ = self._GetAttributes(
            65, ["a_directory", "a_file"], definitions.ATTRIBUTE_TYPE_NTFS_OBJECT_ID
        )
        self.assertEqual(len(tsk_attributes), 1)

        test_attribute = tsk_attributes[0]
        self.assertIsInstance(
            test_attribute, tsk_attribute.TSKObjectIdentifierNTFSAttribute
        )
        self.assertEqual(
            test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_OBJID
        )
        self.assertEqual(
            test_attribute.droid_file_identifier,
            "7ad0b1a5-1d38-4bf3-9c8e-5f3a2b6c1e01",
        )

        tsk_attributes, _ = self._GetAttributes(
            66, ["passwords.txt"], definitions.ATTRIBUTE_TYPE_NTFS_OBJECT_ID
        )
        self.assertEqual(len(tsk_attributes), 0)

    def testAttributesMatchNTFSBackEnd(self):
        """Tests that the attributes match the NTFS back-end."""
        self._TestAttributesMatchNTFSBackEnd(
            definitions.ATTRIBUTE_TYPE_NTFS_OBJECT_ID, self._PROPERTY_NAMES
        )


class TSKSecurityDescriptorNTFSAttributeTest(TSKNTFSAttributeTestCase):
    """Tests the TSK NTFS $SECURITY_DESCRIPTOR attribute."""

    # $MFT and $Secure do not have a $SECURITY_DESCRIPTOR attribute.
    _TEST_FILE_ENTRIES = [
        (5, []),
        (64, ["a_directory"]),
        (65, ["a_directory", "a_file"]),
        (66, ["passwords.txt"]),
        (67, ["a_directory", "another_file"]),
    ]

    _PROPERTY_NAMES = ["security_descriptor"]

    def testAttributeValues(self):
        """Tests the attribute values."""
        tsk_attributes, _ = self._GetAttributes(
            65,
            ["a_directory", "a_file"],
            definitions.ATTRIBUTE_TYPE_NTFS_SECURITY_DESCRIPTOR,
        )
        self.assertEqual(len(tsk_attributes), 1)

        test_attribute = tsk_attributes[0]
        self.assertIsInstance(
            test_attribute, tsk_attribute.TSKSecurityDescriptorNTFSAttribute
        )
        self.assertEqual(
            test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_SEC
        )

        security_descriptor = test_attribute.security_descriptor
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

        # $MFT does not have a $SECURITY_DESCRIPTOR attribute.
        tsk_attributes, _ = self._GetAttributes(
            0, ["$MFT"], definitions.ATTRIBUTE_TYPE_NTFS_SECURITY_DESCRIPTOR
        )
        self.assertEqual(len(tsk_attributes), 0)

    def testAttributesMatchNTFSBackEnd(self):
        """Tests that the attributes match the NTFS back-end."""
        self._TestAttributesMatchNTFSBackEnd(
            definitions.ATTRIBUTE_TYPE_NTFS_SECURITY_DESCRIPTOR, self._PROPERTY_NAMES
        )


class TSKStandardInformationNTFSAttributeTest(TSKNTFSAttributeTestCase):
    """Tests the TSK NTFS $STANDARD_INFORMATION attribute."""

    # pylint: disable=protected-access

    _PROPERTY_NAMES = [
        "access_time",
        "creation_time",
        "entry_modification_time",
        "file_attribute_flags",
        "modification_time",
        "owner_identifier",
        "security_descriptor_identifier",
        "update_sequence_number",
    ]

    def testAttributeValues(self):
        """Tests the attribute values."""
        tsk_attributes, _ = self._GetAttributes(
            65,
            ["a_directory", "a_file"],
            definitions.ATTRIBUTE_TYPE_NTFS_STANDARD_INFORMATION,
        )
        self.assertEqual(len(tsk_attributes), 1)

        test_attribute = tsk_attributes[0]
        self.assertIsInstance(
            test_attribute, tsk_attribute.TSKStandardInformationNTFSAttribute
        )
        self.assertEqual(test_attribute.attribute_type, pytsk3.TSK_FS_ATTR_TYPE_NTFS_SI)
        self.assertEqual(test_attribute.file_attribute_flags, 0x00000020)

        # The $STANDARD_INFORMATION attribute of this file entry is 48 bytes
        # of size and does not contain an owner identifier.
        self.assertIsNone(test_attribute.owner_identifier)
        self.assertIsNone(test_attribute.security_descriptor_identifier)
        self.assertIsNone(test_attribute.update_sequence_number)

        date_time_string = (
            test_attribute.modification_time.CopyToDateTimeStringISO8601()
        )
        self.assertEqual(date_time_string, "2019-08-31T10:22:59.9581788+00:00")

        # The $STANDARD_INFORMATION attribute of $MFT is 72 bytes of size.
        tsk_attributes, _ = self._GetAttributes(
            0, ["$MFT"], definitions.ATTRIBUTE_TYPE_NTFS_STANDARD_INFORMATION
        )
        self.assertEqual(len(tsk_attributes), 1)

        test_attribute = tsk_attributes[0]
        self.assertEqual(test_attribute.owner_identifier, 0)
        self.assertEqual(test_attribute.security_descriptor_identifier, 0)
        self.assertEqual(test_attribute.update_sequence_number, 0)

    def testAttributesMatchNTFSBackEnd(self):
        """Tests that the attributes match the NTFS back-end."""
        self._TestAttributesMatchNTFSBackEnd(
            definitions.ATTRIBUTE_TYPE_NTFS_STANDARD_INFORMATION, self._PROPERTY_NAMES
        )

    def testTSKAttributeAndExtendedAttributeEdgeCases(self):
        """Tests TSKExtendedAttribute IO, non-UTF8 names, and TSKNTFSAttribute
        errors."""
        # Missing tsk_file or tsk_attribute raises BackEndError.
        dummy_attribute = types.SimpleNamespace(
            info=types.SimpleNamespace(type=1, id=0, size=10, name=b"user.test")
        )
        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKAttribute(None, dummy_attribute)
        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKAttribute(object(), None)

        # TSKExtendedAttribute read, seek, get_offset, tell, get_size, seekable, name.
        data = b"0123456789"

        def _ReadRandom(offset, size, _attribute_type, _attribute_identifier):
            """Returns a slice of test data."""
            return data[offset : offset + size]

        fake_file = types.SimpleNamespace(read_random=_ReadRandom)
        extended_attribute = tsk_attribute.TSKExtendedAttribute(
            fake_file, dummy_attribute
        )
        self.assertEqual(extended_attribute.name, "user.test")
        self.assertEqual(extended_attribute.get_size(), 10)
        self.assertEqual(extended_attribute.get_offset(), 0)
        self.assertEqual(extended_attribute.tell(), 0)
        self.assertTrue(extended_attribute.seekable())
        self.assertEqual(extended_attribute.read(4), b"0123")
        extended_attribute.seek(2, os.SEEK_CUR)
        self.assertEqual(extended_attribute.read(2), b"67")
        extended_attribute.seek(-3, os.SEEK_END)
        self.assertEqual(extended_attribute.read(), b"789")
        extended_attribute.seek(0, os.SEEK_SET)
        self.assertEqual(extended_attribute.read(), data)

        with self.assertRaises(OSError):
            extended_attribute.seek(0, 99)
        with self.assertRaises(OSError):
            extended_attribute.seek(-1, os.SEEK_SET)

        # Non-UTF8 name raises BackEndError; None name returns None.
        test_attribute = types.SimpleNamespace(
            info=types.SimpleNamespace(type=1, id=0, size=1, name=b"\xff\xfe")
        )
        with self.assertRaises(errors.BackEndError):
            _ = tsk_attribute.TSKExtendedAttribute(fake_file, test_attribute).name

        none_name_attribute = types.SimpleNamespace(
            info=types.SimpleNamespace(type=1, id=0, size=1, name=None)
        )
        self.assertIsNone(
            tsk_attribute.TSKExtendedAttribute(fake_file, none_name_attribute).name
        )

        # TSKNTFSAttribute base _GetDataTypeMap raises NotImplementedError;
        # read_random OSError and short/corrupt data raise BackEndError.
        with self.assertRaises(NotImplementedError):
            tsk_attribute.TSKNTFSAttribute(fake_file, dummy_attribute)

        def _FailReadRandom(*_args):
            """Raises OSError."""
            raise OSError("read error")

        fail_file = types.SimpleNamespace(read_random=_FailReadRandom)
        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKFileNameNTFSAttribute(fail_file, dummy_attribute)

        short_file = types.SimpleNamespace(read_random=lambda *_args: b"\x00\x01")
        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKFileNameNTFSAttribute(short_file, dummy_attribute)

        # Unknown attribute size (None) returns b"" on read and OSError on SEEK_END.
        unknown_size_attr = types.SimpleNamespace(
            info=types.SimpleNamespace(type=1, id=0, size=None, name=b"user.none")
        )
        unknown_ext = tsk_attribute.TSKExtendedAttribute(fake_file, unknown_size_attr)
        self.assertEqual(unknown_ext.read(), b"")
        with self.assertRaises(OSError):
            unknown_ext.seek(0, os.SEEK_END)

        # Empty security descriptor attribute returns None instead of crashing.
        empty_sec_file = types.SimpleNamespace(read_random=lambda *_args: b"")
        empty_sec_attr = types.SimpleNamespace(
            info=types.SimpleNamespace(type=0x50, id=0, size=0, name=None)
        )
        sec_descriptor_attr = tsk_attribute.TSKSecurityDescriptorNTFSAttribute(
            empty_sec_file, empty_sec_attr
        )
        self.assertIsNone(sec_descriptor_attr.security_descriptor)

        # Oversized NTFS attribute is rejected before allocating memory.
        oversized_attr = types.SimpleNamespace(
            info=types.SimpleNamespace(
                type=0x50,
                id=0,
                size=tsk_attribute.TSKNTFSAttribute._MAXIMUM_ATTRIBUTE_SIZE + 1,
                name=None,
            )
        )
        with self.assertRaises(errors.BackEndError):
            tsk_attribute.TSKSecurityDescriptorNTFSAttribute(
                empty_sec_file, oversized_attr
            )


if __name__ == "__main__":
    unittest.main()
