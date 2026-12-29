#!/usr/bin/env python3
"""Tests for the file entry implementation using pyvsapm."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import apm_file_entry
from dfvfs.vfs import apm_file_system

from tests import test_lib as shared_test_lib


class APMFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the APM file entry."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["apm.dmg"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._apm_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/", parent=self._raw_path_spec
        )

        self._file_system = apm_file_system.APMFileSystem(
            self._resolver_context, self._apm_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    # vsapminfo apm.dmg
    #
    # Apple Partition Map (APM) information:
    # 	Bytes per sector        : 512
    # 	Number of partitions    : 2
    #
    # Partition: 1
    # 	Type                    : Apple_HFS
    # 	Name                    : disk image
    # 	Offset                  : 32768 (0x00008000)
    # 	Size                    : 4153344
    # 	Status flags            : 0x40000033
    # 		Is valid
    # 		Is allocated
    # 		Is readable
    # 		Is writable
    # 		Automatic mount at startup
    #
    # Partition: 2
    # 	Type                    : Apple_Free
    # 	Offset                  : 4186112 (0x003fe000)
    # 	Size                    : 8192
    # 	Status flags            : 0x00000000

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = apm_file_entry.APMFileEntry(
            self._resolver_context,
            self._file_system,
            self._apm_path_spec,
            is_virtual=True,
        )

        self.assertIsNotNone(file_entry)

    # TODO: test _GetDirectory
    # TODO: test _GetSubFileEntries

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "p1")

        # Index takes precedence over location, matching lookup order.
        conflicting_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM,
            entry_index=0,
            location="/",
            parent=self._raw_path_spec,
        )
        conflicting_entry = self._file_system.GetFileEntryByPathSpec(conflicting_spec)
        self.assertIsNotNone(conflicting_entry)
        self.assertEqual(conflicting_entry.name, "p1")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 4153344)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 32768)
        self.assertEqual(extents[0].size, 4153344)

        root_entry = self._file_system.GetRootFileEntry()
        self.assertEqual(root_entry.GetExtents(), [])

    # TODO: test GetAPMPartition

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNone(parent_file_entry)

    def testIsFunctions(self):
        """Test the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_APM, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_APM, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 1)

        expected_sub_file_entry_names = ["p1"]

        sub_file_entry_names = []
        sub_file_entry_indices = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)
            sub_file_entry_indices.append(sub_file_entry.path_spec.entry_index)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )
        self.assertEqual(sub_file_entry_indices, [0])

    def testDataStreams(self):
        """Test the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

        # Out-of-bounds partition index returns None safely.
        oob_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=99, parent=self._raw_path_spec
        )
        self.assertIsNone(self._file_system.GetAPMPartitionByPathSpec(oob_spec))


if __name__ == "__main__":
    unittest.main()
