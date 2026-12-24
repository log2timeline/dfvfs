#!/usr/bin/env python3
"""Tests for the file-like object implementation using pysmraw."""

import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.file_io import raw_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests.file_io import test_lib


class RawFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the RAW storage media image file-like object on a RAW image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._raw_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._raw_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._raw_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._raw_path_spec)


class SplitRawFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the RAW storage media image file-like object on a split RAW image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.splitraw.000"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._raw_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._raw_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._raw_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._raw_path_spec)

    def testNonSystemLevelAndClosedErrors(self):
        """Tests RawFile opened via non-system-level parent and closed get_size."""
        resolver_context = context.Context()
        closed_raw = raw_file_io.RawFile(resolver_context, self._raw_path_spec)
        with self.assertRaises(OSError):
            closed_raw.get_size()

        # FakePathSpec parent uses FakeFileSystem instead of host pysmraw.glob.
        fake_root_spec = fake_path_spec.FakePathSpec(location="/")
        test_file_system = fake_file_system.FakeFileSystem(
            resolver_context, fake_root_spec
        )
        test_file_system.AddFileEntry("/disk.raw", file_data=b"R" * 512)
        resolver_context.CacheFileSystem(fake_root_spec, test_file_system)

        fake_parent = fake_path_spec.FakePathSpec(location="/disk.raw")
        fake_parent_file = fake_file_io.FakeFile(
            resolver_context, fake_parent, b"R" * 512
        )
        fake_parent_file.Open()
        resolver_context.CacheFileObject(fake_parent, fake_parent_file)
        fake_raw = raw_file_io.RawFile(
            resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW, parent=fake_parent
            ),
        )
        fake_raw.Open()
        try:
            self.assertEqual(fake_raw.get_size(), 512)
            self.assertEqual(fake_raw.read(4), b"RRRR")
        finally:
            fake_raw.close()

        # Missing segment files in FakeFileSystem raises OSError.
        missing_parent = fake_path_spec.FakePathSpec(location="/missing.raw")
        missing_raw = raw_file_io.RawFile(
            resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW, parent=missing_parent
            ),
        )
        with self.assertRaises(OSError):
            missing_raw.Open()


if __name__ == "__main__":
    unittest.main()
