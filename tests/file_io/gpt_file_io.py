#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyvsgpt."""

import os
import types
import unittest

from dfvfs.file_io import gpt_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class GPTImageFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the GUID Partition Table (GPT) file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._gpt_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, entry_index=0, parent=test_raw_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._gpt_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._gpt_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._gpt_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._gpt_path_spec)

    def testGPTFileDirectAndErrors(self):
        """Tests GPTFile directly including seek, read, and error paths."""
        root_gpt_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT,
            location="/",
            parent=self._gpt_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            gpt_file_io.GPTFile(self._resolver_context, root_gpt_path_spec).Open()

        out_of_bounds_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT,
            entry_index=99,
            parent=self._gpt_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            gpt_file_io.GPTFile(self._resolver_context, out_of_bounds_path_spec).Open()

        gpt_file = gpt_file_io.GPTFile(self._resolver_context, self._gpt_path_spec)
        with self.assertRaises(OSError):
            gpt_file.read()
        with self.assertRaises(OSError):
            gpt_file.seek(0)
        with self.assertRaises(OSError):
            gpt_file.get_offset()
        with self.assertRaises(OSError):
            gpt_file.get_size()

        gpt_file.Open()
        try:
            size = gpt_file.get_size()
            self.assertGreater(size, 0)
            self.assertEqual(gpt_file.get_offset(), 0)

            gpt_file.seek(16, os.SEEK_SET)
            gpt_file.seek(4, os.SEEK_CUR)
            self.assertEqual(gpt_file.get_offset(), 20)
            gpt_file.seek(-4, os.SEEK_END)
            self.assertEqual(len(gpt_file.read()), 4)
            self.assertEqual(gpt_file.read(4), b"")

            with self.assertRaises(OSError):
                gpt_file.seek(0, 99)
            with self.assertRaises(OSError):
                gpt_file.seek(-1, os.SEEK_SET)

            # Negative read size clamps to the partition boundary.
            gpt_file.seek(-4, os.SEEK_END)
            self.assertEqual(len(gpt_file.read(-1)), 4)

            gpt_file._current_offset = -1
            with self.assertRaises(OSError):
                gpt_file.read(1)
            with self.assertRaises(OSError):
                gpt_file.seek(0)
            gpt_file._current_offset = 0
            gpt_file._range_size = -1
            with self.assertRaises(OSError):
                gpt_file.read(1)
        finally:
            gpt_file.close()

        # Partition range_size exceeding parent size is clamped to parent EOF.
        clamped_context = context.Context()
        clamped_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT,
            entry_index=0,
            parent=self._gpt_path_spec.parent,
        )
        clamped_fs = resolver.Resolver.OpenFileSystem(
            clamped_spec, resolver_context=clamped_context
        )
        real_partition = clamped_fs.GetGPTVolume().get_partition_by_identifier(0)
        parent_file = resolver.Resolver.OpenFileObject(
            clamped_spec.parent, resolver_context=clamped_context
        )
        parent_size = parent_file.get_size()
        expected_clamped = max(0, parent_size - real_partition.get_volume_offset())

        fake_partition = types.SimpleNamespace(
            get_volume_offset=real_partition.get_volume_offset,
            get_size=lambda: parent_size + 10**9,
        )
        fake_volume = types.SimpleNamespace(
            has_partition_with_identifier=lambda _index: True,
            get_partition_by_identifier=lambda _index: fake_partition,
        )
        original_get_gpt_volume = clamped_fs.GetGPTVolume
        clamped_fs.GetGPTVolume = lambda: fake_volume
        try:
            clamped_gpt = gpt_file_io.GPTFile(clamped_context, clamped_spec)
            clamped_gpt.Open()
            try:
                self.assertEqual(clamped_gpt.get_size(), expected_clamped)
            finally:
                clamped_gpt.close()
        finally:
            clamped_fs.GetGPTVolume = original_get_gpt_volume
            clamped_context.Empty()


if __name__ == "__main__":
    unittest.main()
