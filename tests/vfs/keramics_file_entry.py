#!/usr/bin/env python3
"""Tests for the file entry implementation using pyfsext."""

import types
import unittest

try:
    from pykeramics import vfs as pykeramics_vfs
except ImportError:
    pykeramics_vfs = None

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

try:
    from dfvfs.vfs import keramics_attribute
    from dfvfs.vfs import keramics_file_entry
    from dfvfs.vfs import keramics_file_system
except ImportError:
    pykeramics_vfs = None

from tests import test_lib as shared_test_lib


class _FakeDateTime:
    """Base synthetic datetime value."""

    timestamp = 100


@unittest.skipIf(pykeramics_vfs is None, "requires pykeramics")
class KeramicsFileEntryTestWithEXT2(shared_test_lib.BaseTestCase):
    """Tests the Keramics file entry on an ext2 image."""

    # pylint: disable=protected-access

    def GetPathSpec(self, path):
        """Retrieves a path specification of the test file.

        Args:
          path (str): path of the test file within the test image.

        Returns:
          PathSpec: path specification of the test file.
        """
        image_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(image_path)

        os_location = pykeramics_vfs.VfsLocation.new_base_from_string(
            pykeramics_vfs.VfsType.OS, image_path
        )
        ext_location = os_location.new_with_layer_from_string(
            pykeramics_vfs.VfsType.EXT, path
        )
        return path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_KERAMICS, location=ext_location
        )

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

        path_spec = self.GetPathSpec("/")
        self._file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        path_spec = self.GetPathSpec("/")
        pykeramics_file_entry = self._file_system.GetKeramicsFileEntryByPathSpec(
            path_spec
        )
        test_file_entry = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec,
            pykeramics_file_entry=pykeramics_file_entry,
        )
        self.assertIsNotNone(test_file_entry)

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(test_file_entry)
        self.assertIsNotNone(test_file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(test_file_entry)
        self.assertIsNotNone(test_file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(test_file_entry)
        self.assertIsNone(test_file_entry.creation_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(test_file_entry)
        self.assertIsNotNone(test_file_entry.modification_time)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = self.GetPathSpec("/a_directory/a_file")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 2)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(
            test_attribute, keramics_attribute.KeramicsExtendedAttribute
        )
        self.assertEqual(test_attribute.name, "user.myxattr")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"My extended attribute")

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        stat_attribute = test_file_entry._GetStatAttribute()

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
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        extents = test_file_entry.GetExtents()
        # TODO: add support for extents
        self.assertEqual(len(extents), 0)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = self.GetPathSpec("/a_directory/a_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(test_file_entry)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = self.GetPathSpec("/a_link")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        linked_file_entry = test_file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        parent_file_entry = test_file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertFalse(test_file_entry.IsRoot())
        self.assertFalse(test_file_entry.IsVirtual())
        self.assertTrue(test_file_entry.IsAllocated())

        self.assertFalse(test_file_entry.IsDevice())
        self.assertFalse(test_file_entry.IsDirectory())
        self.assertTrue(test_file_entry.IsFile())
        self.assertFalse(test_file_entry.IsLink())
        self.assertFalse(test_file_entry.IsPipe())
        self.assertFalse(test_file_entry.IsSocket())

        path_spec = self.GetPathSpec("/a_directory")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertFalse(test_file_entry.IsRoot())
        self.assertFalse(test_file_entry.IsVirtual())
        self.assertTrue(test_file_entry.IsAllocated())

        self.assertFalse(test_file_entry.IsDevice())
        self.assertTrue(test_file_entry.IsDirectory())
        self.assertFalse(test_file_entry.IsFile())
        self.assertFalse(test_file_entry.IsLink())
        self.assertFalse(test_file_entry.IsPipe())
        self.assertFalse(test_file_entry.IsSocket())

        path_spec = self.GetPathSpec("/")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertTrue(test_file_entry.IsRoot())
        self.assertFalse(test_file_entry.IsVirtual())
        self.assertTrue(test_file_entry.IsAllocated())

        self.assertFalse(test_file_entry.IsDevice())
        self.assertTrue(test_file_entry.IsDirectory())
        self.assertFalse(test_file_entry.IsFile())
        self.assertFalse(test_file_entry.IsLink())
        self.assertFalse(test_file_entry.IsPipe())
        self.assertFalse(test_file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = self.GetPathSpec("/")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertEqual(test_file_entry.number_of_sub_file_entries, 4)

        expected_sub_file_entry_names = [
            "a_directory",
            "a_link",
            "lost+found",
            "passwords.txt",
        ]
        sub_file_entry_names = []

        for sub_file_entry in test_file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)
            self.assertIs(sub_file_entry.GetFileSystem(), self._file_system)
            if sub_file_entry.name == "a_directory":
                nested_names = [child.name for child in sub_file_entry.sub_file_entries]
                self.assertIn("another_file", nested_names)
                parent_entry = sub_file_entry.GetParentFileEntry()
                self.assertIsNotNone(parent_entry)
                self.assertIs(parent_entry.GetFileSystem(), self._file_system)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertEqual(test_file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in test_file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = self.GetPathSpec("/a_directory")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        self.assertEqual(test_file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in test_file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        test_file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(test_file_entry)

        data_stream_name = ""
        data_stream = test_file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)

    def testEdgeCasesAndErrors(self):
        """Tests KeramicsFileEntry date types, errors, links, and properties."""
        path_spec = self.GetPathSpec("/a_directory/another_file")
        with self.assertRaises(errors.BackEndError):
            keramics_file_entry.KeramicsFileEntry(
                self._resolver_context, self._file_system, path_spec
            )

        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        # Named data stream raises NotSupported; GetExtents returns [].
        with self.assertRaises(errors.NotSupported):
            file_entry.GetKeramicsDataStream(name="ads")
        self.assertEqual(file_entry.GetExtents(), [])

        directory_entry = self._file_system.GetFileEntryByPathSpec(
            self.GetPathSpec("/")
        )
        self.assertEqual(directory_entry.GetExtents(), [])

        # _GetDateTimeValue for all supported pykeramics datetime types + unsupported.
        fake_datetime_module = types.SimpleNamespace(
            FatDate=type("FatDate", (_FakeDateTime,), {}),
            FatTimeDate=type("FatTimeDate", (_FakeDateTime,), {}),
            FatTimeDate10Ms=type("FatTimeDate10Ms", (_FakeDateTime,), {}),
            Filetime=type("Filetime", (_FakeDateTime,), {}),
            PosixTime32=type("PosixTime32", (_FakeDateTime,), {}),
            PosixTime64Ns=type("PosixTime64Ns", (_FakeDateTime,), {}),
        )
        original_datetime_module = keramics_file_entry.pykeramics_datetime
        keramics_file_entry.pykeramics_datetime = fake_datetime_module
        try:
            for attribute_name in (
                "FatDate",
                "FatTimeDate",
                "FatTimeDate10Ms",
                "Filetime",
                "PosixTime32",
                "PosixTime64Ns",
            ):
                value = file_entry._GetDateTimeValue(
                    getattr(fake_datetime_module, attribute_name)()
                )
                self.assertIsNotNone(value)

            # PosixTime64Ns combines seconds * 10^9 + fraction nanoseconds.
            ns_dt = fake_datetime_module.PosixTime64Ns()
            ns_dt.timestamp = 1700000000
            ns_dt.fraction = 987654321
            converted = file_entry._GetDateTimeValue(ns_dt)
            self.assertEqual(converted.timestamp, 1700000000987654321)
        finally:
            keramics_file_entry.pykeramics_datetime = original_datetime_module

        # Real pykeramics VfsFileEntry lacks deletion_time -> returns None.
        self.assertIsNone(file_entry.deletion_time)

        with self.assertRaises(errors.BackEndError):
            file_entry._GetDateTimeValue(object())

        # _GetAttributes RuntimeError handling.
        def _FailGetNumberOfExtendedAttributes():
            """Raises RuntimeError."""
            raise RuntimeError("num fail")

        def _FailGet(_index):
            """Raises RuntimeError."""
            raise RuntimeError("get fail")

        fake_keramics_file_entry1 = types.SimpleNamespace(
            name=None,
            file_type=pykeramics_vfs.VfsFileType.FILE,
            device_identifier=0x0102,
            group_identifier=0,
            inode_number=1,
            file_mode=0o100644,
            number_of_links=1,
            owner_identifier=0,
            size=10,
            get_number_of_extended_attributes=_FailGetNumberOfExtendedAttributes,
        )
        file_entry1 = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec,
            pykeramics_file_entry=fake_keramics_file_entry1,
        )
        self.assertEqual(file_entry1._GetStatAttribute().device_number, (1, 2))
        with self.assertRaises(errors.BackEndError):
            file_entry1._GetAttributes()

        fake_keramics_file_entry2 = types.SimpleNamespace(
            name=None,
            file_type=pykeramics_vfs.VfsFileType.FILE,
            get_number_of_extended_attributes=lambda: 1,
            get_extended_attribute_by_index=_FailGet,
            symbolic_link_target=None,
        )
        file_entry2 = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec,
            pykeramics_file_entry=fake_keramics_file_entry2,
        )
        with self.assertRaises(errors.BackEndError):
            file_entry2._GetAttributes()
        self.assertIsNone(file_entry2.GetLinkedFileEntry())

        # _GetSubFileEntries missing sub file entry raises BackEndError;
        # GetParentFileEntry and GetLinkedFileEntry returning None.
        fake_file_system = types.SimpleNamespace(
            GetKeramicsFileEntryByPathSpec=lambda _path_spec: None
        )
        file_entry_missing_parent = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            fake_file_system,
            path_spec,
            pykeramics_file_entry=fake_keramics_file_entry2,
        )
        self.assertIsNone(file_entry_missing_parent.GetParentFileEntry())

        file_entry_missing_sub_entry = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            fake_file_system,
            self.GetPathSpec("/"),
            pykeramics_file_entry=directory_entry._keramics_file_entry,
        )
        file_entry_missing_sub_entry._directory = types.SimpleNamespace(
            GetEntriesWithFileEntries=lambda: [(path_spec, None)]
        )
        with self.assertRaises(errors.BackEndError):
            list(file_entry_missing_sub_entry._GetSubFileEntries())

        # RuntimeError in get_number_of_sub_file_entries raises BackEndError.
        def _FailNumberOfSubFileEntries():
            """Raises RuntimeError."""
            raise RuntimeError("sub entry count failure")

        failing_dir_entry = keramics_file_entry.KeramicsFileEntry(
            self._resolver_context,
            self._file_system,
            self.GetPathSpec("/"),
            is_root=True,
            pykeramics_file_entry=types.SimpleNamespace(
                name=None,
                file_type=pykeramics_vfs.VfsFileType.DIRECTORY,
                get_number_of_sub_file_entries=_FailNumberOfSubFileEntries,
            ),
        )
        with self.assertRaises(errors.BackEndError):
            _ = failing_dir_entry.number_of_sub_file_entries

        # Symbolic link entry (relative and absolute targets) via GetLinkedFileEntry.
        link_path_spec = self.GetPathSpec("/a_link")
        link_entry = self._file_system.GetFileEntryByPathSpec(link_path_spec)
        if link_entry is not None:
            linked = link_entry.GetLinkedFileEntry()
            self.assertIsNotNone(linked)
            # Missing linked target returns None.
            link_missing = keramics_file_entry.KeramicsFileEntry(
                self._resolver_context,
                fake_file_system,
                link_path_spec,
                pykeramics_file_entry=link_entry._keramics_file_entry,
            )
            self.assertIsNone(link_missing.GetLinkedFileEntry())


if __name__ == "__main__":
    unittest.main()
