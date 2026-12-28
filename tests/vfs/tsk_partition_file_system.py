#!/usr/bin/env python3
"""Tests for a partition file system implementation using pytsk3."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import tsk_partition_file_system

from tests import test_lib as shared_test_lib


class TSKPartitionFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the TSK partition file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tsk_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/",
            parent=self._os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    # mmls test_data/mbr.raw
    # DOS Partition Table
    # Offset Sector: 0
    # Units are in 512-byte sectors
    #
    #      Slot    Start        End          Length       Description
    # 00:  Meta    0000000000   0000000000   0000000001   Primary Table (#0)
    # 01:  -----   0000000000   0000000000   0000000001   Unallocated
    # 02:  00:00   0000000001   0000000350   0000000350   Linux (0x83)
    # 03:  Meta    0000000351   0000002879   0000002529   DOS Extended (0x05)
    # 04:  Meta    0000000351   0000000351   0000000001   Extended Table (#1)
    # 05:  -----   0000000351   0000000351   0000000001   Unallocated
    # 06:  01:00   0000000352   0000002879   0000002528   Linux (0x83)

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = tsk_partition_file_system.TSKPartitionFileSystem(
            self._resolver_context, self._tsk_partition_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = tsk_partition_file_system.TSKPartitionFileSystem(
            self._resolver_context, self._tsk_partition_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/",
            parent=self._os_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=3,
            parent=self._os_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=6,
            parent=self._os_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p2",
            parent=self._os_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=9,
            parent=self._os_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p0",
            parent=self._os_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p9",
            parent=self._os_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = tsk_partition_file_system.TSKPartitionFileSystem(
            self._resolver_context, self._tsk_partition_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/",
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=3,
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=6,
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "p5")
        self.assertEqual(file_entry.path_spec.location, "/p5")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p2",
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "p2")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            part_index=9,
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p0",
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p9",
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        # Invalid part_index paired with location="/" must not fall back to root.
        bad_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/",
            part_index=99,
            parent=self._os_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_root_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_root_spec))

        # Conflicting location paired with part_index or start_offset adopts the
        # canonical partition name matching the resolved slot.
        for kwargs, expected_name in (
            ({"location": "/", "part_index": 2}, "p1"),
            ({"location": "/p5", "part_index": 2}, "p1"),
            ({"location": "/p1", "part_index": 0}, ""),
            ({"location": "/", "start_offset": 512}, "p1"),
        ):
            mixed_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK_PARTITION,
                parent=self._os_path_spec,
                **kwargs,
            )
            mixed_entry = file_system.GetFileEntryByPathSpec(mixed_spec)
            self.assertIsNotNone(mixed_entry)
            self.assertEqual(mixed_entry.name, expected_name)

        # Boolean or non-integer part_index / start_offset returns False / None.
        for bad_kwargs in (
            {"part_index": True},
            {"part_index": "1"},
            {"start_offset": False},
        ):
            bad_type_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK_PARTITION,
                parent=self._os_path_spec,
                **bad_kwargs,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_type_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_type_spec))

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = tsk_partition_file_system.TSKPartitionFileSystem(
            self._resolver_context, self._tsk_partition_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")


if __name__ == "__main__":
    unittest.main()
