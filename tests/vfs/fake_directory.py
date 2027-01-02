#!/usr/bin/env python3
"""Tests for the fake directory implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import fake_directory
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class FakeDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the fake directory."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        self._fake_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        self._file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )

        self._file_system.AddFileEntry(
            "/test_data/testdir_fake",
            file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY,
        )
        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/file1.txt", file_data=b"FILE1"
        )
        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/file2.txt", file_data=b"FILE2"
        )
        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/file3.txt", file_data=b"FILE3"
        )
        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/file4.txt", file_data=b"FILE4"
        )
        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/file5.txt", file_data=b"FILE5"
        )

        self._file_system.AddFileEntry(
            "/test_data/testdir_fake/link1.txt",
            file_entry_type=definitions.FILE_ENTRY_TYPE_LINK,
            link_data="/test_data/testdir_fake/file1.txt",
        )

        self._test_file = "/test_data/testdir_fake"

        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = fake_directory.FakeDirectory(
            self._file_system, self._fake_path_spec
        )

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        directory = fake_directory.FakeDirectory(
            self._file_system, self._fake_path_spec
        )

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 0)

    def testEntriesGeneratorWithEntries(self):
        """Tests the _EntriesGenerator function on directories that have entries."""
        # Note that "/ab" shares its prefix with "/a".
        file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._fake_path_spec
        )
        for path, file_entry_type in (
            ("/a", definitions.FILE_ENTRY_TYPE_DIRECTORY),
            ("/a/b.txt", definitions.FILE_ENTRY_TYPE_FILE),
            ("/a/c", definitions.FILE_ENTRY_TYPE_DIRECTORY),
            ("/a/c/d.txt", definitions.FILE_ENTRY_TYPE_FILE),
            ("/ab", definitions.FILE_ENTRY_TYPE_DIRECTORY),
            ("/ab/f.txt", definitions.FILE_ENTRY_TYPE_FILE),
            ("/e.txt", definitions.FILE_ENTRY_TYPE_FILE),
        ):
            file_system.AddFileEntry(path, file_entry_type=file_entry_type)

        for location, expected_locations in (
            ("/", ["/a", "/ab", "/e.txt"]),
            ("/a", ["/a/b.txt", "/a/c"]),
            ("/a/", ["/a/b.txt", "/a/c"]),
            ("/a/c", ["/a/c/d.txt"]),
            ("/ab", ["/ab/f.txt"]),
            ("/none", []),
        ):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAKE, location=location
            )
            directory = fake_directory.FakeDirectory(file_system, path_spec)
            locations = [entry.location for entry in directory.entries]

            with self.subTest(location=location):
                self.assertEqual(locations, expected_locations)


if __name__ == "__main__":
    unittest.main()
