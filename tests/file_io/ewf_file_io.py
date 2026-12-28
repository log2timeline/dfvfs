#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyewf."""

import unittest

from dfvfs.file_io import ewf_file_io
from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests.file_io import test_lib


class EWFFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the EWF image file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.E01"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._ewf_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EWF, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._ewf_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._ewf_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EWF, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._ewf_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._ewf_path_spec)


class SplitEWFFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the EWF image file-like object on a split EWF image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.split.E01"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._ewf_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EWF, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._ewf_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._ewf_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EWF, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._ewf_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._ewf_path_spec)

    def testNonSystemLevelAndClosedErrors(self):
        """Tests EWFFile opened via non-system-level parent and closed get_size."""
        resolver_context = context.Context()
        closed_ewf = ewf_file_io.EWFFile(resolver_context, self._ewf_path_spec)
        with self.assertRaises(OSError):
            closed_ewf.get_size()

        # FakePathSpec parent uses FakeFileSystem instead of host pyewf.glob.
        test_path = self._GetTestFilePath(["ext2.E01"])
        self._SkipIfPathNotExists(test_path)
        with open(test_path, "rb") as file_handle:
            ewf_data = file_handle.read()

        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_file_system = fake_file_system.FakeFileSystem(
            resolver_context, root_path_spec
        )
        test_file_system.AddFileEntry("/ext2.E01", file_data=ewf_data)
        resolver_context.CacheFileSystem(root_path_spec, test_file_system)

        fake_parent = fake_path_spec.FakePathSpec(location="/ext2.E01")
        fake_parent_file = fake_file_io.FakeFile(
            resolver_context, fake_parent, ewf_data
        )
        fake_parent_file.Open()
        resolver_context.CacheFileObject(fake_parent, fake_parent_file)
        ewf_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EWF, parent=fake_parent
        )
        ewf_file = ewf_file_io.EWFFile(resolver_context, ewf_path_spec)
        ewf_file.Open()
        try:
            media_size = ewf_file.get_size()
            self.assertGreater(media_size, 0)
            # Direct read() and read(-1) normalize to remaining bytes.
            ewf_file.seek(media_size - 16)
            self.assertEqual(len(ewf_file.read()), 16)
            ewf_file.seek(media_size - 8)
            self.assertEqual(len(ewf_file.read(-1)), 8)
            self.assertEqual(ewf_file.read(0), b"")
            self.assertEqual(ewf_file.read(), b"")
        finally:
            ewf_file.close()

        # Missing segment files in FakeFileSystem raises OSError.
        missing_parent = fake_path_spec.FakePathSpec(location="/missing.E01")
        missing_ewf = ewf_file_io.EWFFile(
            resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_EWF, parent=missing_parent
            ),
        )
        with self.assertRaises(OSError):
            missing_ewf.Open()


if __name__ == "__main__":
    unittest.main()
