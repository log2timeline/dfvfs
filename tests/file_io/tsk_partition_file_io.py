#!/usr/bin/env python3
"""Tests for the file-like object implementation using TSK partition."""

import unittest

from dfvfs.file_io import tsk_partition_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class TSKPartitionFileTest(test_lib.MBRPartitionedImageFileTestCase):
    """Tests the SleuthKit (TSK) partition file-like object on MBR partitions."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def testOpenClose(self):
        """Test the open and close functionality."""
        self._TestOpenClose(self._os_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._os_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._os_path_spec)

    def testErrorPathsAndSectorSize(self):
        """Tests TSKPartitionFile error paths and explicit sector_size handling."""
        resolver_context = context.Context()

        # Missing parent raises PathSpecError.
        no_parent_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._os_path_spec,
        )
        no_parent_spec.parent = None
        with self.assertRaises(errors.PathSpecError):
            tsk_partition_file_io.TSKPartitionFile(
                resolver_context, no_parent_spec
            ).Open()

        # Explicit sector_size=512 opens cleanly and exposes partition size.
        sector_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            sector_size=512,
            parent=self._os_path_spec,
        )
        part_file = tsk_partition_file_io.TSKPartitionFile(
            resolver_context, sector_spec
        )
        part_file.Open()
        try:
            self.assertEqual(part_file.get_size(), self._SIZE_P1)
        finally:
            part_file.close()


if __name__ == "__main__":
    unittest.main()
