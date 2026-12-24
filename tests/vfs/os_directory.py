#!/usr/bin/env python3
"""Tests for the operating system directory implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import os_directory
from dfvfs.vfs import os_file_system

from tests import test_lib as shared_test_lib


class OSDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the operating system directory."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        self._file_system = os_file_system.OSFileSystem(
            self._resolver_context, self._os_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = os_directory.OSDirectory(self._file_system, self._os_path_spec)

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        directory = os_directory.OSDirectory(self._file_system, self._os_path_spec)

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 6)

    def testMountedAndErrorHandling(self):
        """Tests mounted OSDirectory and PermissionError/OSError wrapping."""
        from dfvfs.lib import errors  # pylint: disable=import-outside-toplevel

        self._resolver_context.RegisterMountPoint("test_mount", self._os_path_spec)
        try:
            mount_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="test_mount"
            )
            mounted_os_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location=self._file_system.PATH_SEPARATOR,
                parent=mount_spec,
            )
            mounted_dir = os_directory.OSDirectory(self._file_system, mounted_os_spec)
            mounted_entries = list(mounted_dir.entries)
            self.assertEqual(len(mounted_entries), 6)
            self.assertEqual(mounted_entries[0].parent, mount_spec)
        finally:
            self._resolver_context.DeregisterMountPoint("test_mount")

        missing_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/nonexistent_dfvfs_dir_12345"
        )
        missing_dir = os_directory.OSDirectory(self._file_system, missing_spec)
        with self.assertRaises(errors.BackEndError):
            list(missing_dir.entries)

        # GetEntryWithLocationByName rejects NUL/separator names and checks
        # exact directory entry names when case_sensitive=True.
        directory = os_directory.OSDirectory(self._file_system, self._os_path_spec)
        for bad_name in ("", ".", "..", "a\x00b", "sub/file", "file1.txt/"):
            self.assertIsNone(directory.GetEntryWithLocationByName(bad_name))
        self.assertIsNone(
            directory.GetEntryWithLocationByName("FILE1.TXT", case_sensitive=True)
        )
        ci_match = directory.GetEntryWithLocationByName(
            "FILE1.TXT", case_sensitive=False
        )
        self.assertIsNotNone(ci_match)
        self.assertTrue(ci_match[1].endswith("file1.txt"))


if __name__ == "__main__":
    unittest.main()
