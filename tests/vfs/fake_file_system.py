#!/usr/bin/env python3
"""Tests for the fake file system implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class FakeFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests for the fake file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        self._fake_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.AddFileEntry(
            "/test_data/testdir_fake/file1.txt", file_data=b"FILE1"
        )

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE,
            location="/test_data/testdir_fake/file1.txt",
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE,
            location="/test_data/testdir_fake/file6.txt",
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.AddFileEntry(
            "/test_data/testdir_fake/file1.txt", file_data=b"FILE1"
        )

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE,
            location="/test_data/testdir_fake/file1.txt",
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "file1.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE,
            location="/test_data/testdir_fake/file6.txt",
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testErrorBranches(self):
        """Tests FakeFileSystem _Open, AddFileEntry, and GetFileEntryByPath errors."""
        # _Open with parent raises PathSpecError.
        parent_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )
        parent_path_spec.parent = parent_path_spec
        with self.assertRaises(errors.PathSpecError):
            fake_file_system.FakeFileSystem(
                self._resolver_context, parent_path_spec
            ).Open()

        # AddFileEntry duplicate path, file_data on non-file, link_data on non-link.
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAKE, location="/"
            ),
        )
        with self.assertRaises(KeyError):
            file_system.AddFileEntry("/")
        with self.assertRaises(ValueError):
            file_system.AddFileEntry(
                "/directory_with_data",
                file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY,
                file_data=b"data",
            )
        with self.assertRaises(ValueError):
            file_system.AddFileEntry(
                "/file_with_link",
                file_entry_type=definitions.FILE_ENTRY_TYPE_FILE,
                link_data="/target",
            )

        self.assertIsNone(file_system.GetFileEntryByPath(None))
        for bad_location in (b"/norm_dir", 123):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAKE, location=bad_location
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertEqual(file_system.GetChildPaths(bad_location), [])
            self.assertIsNone(file_system.GetDataByPath(bad_location))

        # Unnormalized paths with trailing/double slashes are normalized on
        # AddFileEntry so directory traversal never yields None.
        file_system.AddFileEntry(
            "/norm_dir/", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        file_system.AddFileEntry("//norm_dir//child.txt", file_data=b"hello")
        file_system.AddFileEntry(
            "/norm_dir/link",
            file_entry_type=definitions.FILE_ENTRY_TYPE_LINK,
            link_data="child.txt",
        )
        root = file_system.GetRootFileEntry()
        norm_dir = root.GetSubFileEntryByName("norm_dir")
        self.assertIsNotNone(norm_dir)
        link_entry = norm_dir.GetSubFileEntryByName("link")
        self.assertIsNotNone(link_entry)
        linked = link_entry.GetLinkedFileEntry()
        self.assertIsNotNone(linked)
        self.assertEqual(linked.name, "child.txt")


if __name__ == "__main__":
    unittest.main()
