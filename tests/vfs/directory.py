#!/usr/bin/env python3
"""Tests for the VFS directory interface."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.path import ext_path_spec
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import directory
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class DirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the VFS directory interface."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        self._path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        self._file_system = fake_file_system.FakeFileSystem(
            self._resolver_context, self._path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        test_directory = directory.Directory(self._file_system, self._path_spec)

        generator = test_directory._EntriesGenerator()
        self.assertIsNotNone(generator)

    def testEntries(self):
        """Tests the entries property."""
        test_directory = directory.Directory(self._file_system, self._path_spec)

        self.assertEqual(list(test_directory.entries), [])

    def testSubFileEntryDirectorySkipsEmptyNames(self):
        """Tests SubFileEntryDirectory skips sub entries with None or empty name."""

        class _TestSubDirectory(directory.SubFileEntryDirectory):
            """Test SubFileEntryDirectory subclass."""

            _IDENTIFIER_ATTRIBUTE = "identifier"
            _PATH_SPEC_CLASS = ext_path_spec.EXTPathSpec
            _PATH_SPEC_IDENTIFIER_ARGUMENT = "inode"

        parent_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/disk.raw"
        )
        directory_spec = ext_path_spec.EXTPathSpec(
            inode=2, location="/", parent=parent_spec
        )
        native_dir = types.SimpleNamespace(
            sub_file_entries=[
                types.SimpleNamespace(name=None, identifier=3),
                types.SimpleNamespace(name="", identifier=4),
                types.SimpleNamespace(name="valid.txt", identifier=5),
            ]
        )
        sub_directory = _TestSubDirectory(self._file_system, directory_spec, native_dir)
        entries = list(sub_directory.entries)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].location, "/valid.txt")
        self.assertEqual(entries[0].inode, 5)


if __name__ == "__main__":
    unittest.main()
