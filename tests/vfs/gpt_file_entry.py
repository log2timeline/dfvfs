#!/usr/bin/env python3
"""Tests for the file entry implementation using pyvsgpt."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import gpt_file_entry
from dfvfs.vfs import gpt_file_system

from tests import test_lib as shared_test_lib


class GPTFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the GPT file entry."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._gpt_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=self._raw_path_spec
        )

        self._file_system = gpt_file_system.GPTFileSystem(
            self._resolver_context, self._gpt_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    # vsgptinfo gpt.raw
    #
    # GUID Partition Table (GPT) information:
    #   Disk identifier      : e86e657a-d840-4c09-afe3-a1a5f665cf44
    #   Bytes per sector     : 512
    #   Number of partitions : 2
    #
    # Partition: 1
    #   Identifier           : 1e25588c-27a9-4094-868c-2f257021f87b
    #   Type identifier      : 0fc63daf-8483-4772-8e79-3d69d8477de4
    #   Type                 : 0x00 (Empty)
    #   Offset               : 1048576 (0x00100000)
    #   Size                 : 65536
    #
    # Partition: 2
    #   Identifier           : 53d86ccf-3188-4b54-90d8-81866426b70a
    #   Type identifier      : 0fc63daf-8483-4772-8e79-3d69d8477de4
    #   Type                 : 0x00 (Empty)
    #   Offset               : 2097152 (0x00200000)
    #   Size                 : 65536

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = gpt_file_entry.GPTFileEntry(
            self._resolver_context,
            self._file_system,
            self._gpt_path_spec,
            is_virtual=True,
        )

        self.assertIsNotNone(file_entry)

    # TODO: test _GetDirectory
    # TODO: test _GetSubFileEntries

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "p1")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 65536)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 1048576)
        self.assertEqual(extents[0].size, 65536)

        root_entry = self._file_system.GetRootFileEntry()
        self.assertEqual(root_entry.GetExtents(), [])

    # TODO: test GetGPTPartition

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNone(parent_file_entry)

    def testIsFunctions(self):
        """Test the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_GPT, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_GPT, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

        expected_sub_file_entry_names = ["p1", "p2"]

        sub_file_entry_names = []
        sub_file_entry_indices = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)
            sub_file_entry_indices.append(sub_file_entry.path_spec.entry_index)
            self.assertIsNotNone(sub_file_entry.GetParentFileEntry())

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )
        self.assertEqual(sub_file_entry_indices, [0, 1])

    def testDataStreams(self):
        """Test the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=self._raw_path_spec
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
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)


if __name__ == "__main__":
    unittest.main()
