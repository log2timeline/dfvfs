#!/usr/bin/env python3
"""Tests for the file system implementation using pyfshfs."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import hfs_file_system

from tests import test_lib as shared_test_lib


class HFSFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the HFS file entry."""

    # pylint: disable=protected-access

    _IDENTIFIER_PASSWORDS_TXT = 20

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["hfsplus.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._hfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS, location="/", parent=self._raw_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/bogus.txt",
            parent=self._raw_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertFalse(result)

        for bad_identifier in (
            -1,
            True,
            (1 << 32) + self._IDENTIFIER_PASSWORDS_TXT,
            (1 << 32) + file_system.ROOT_DIRECTORY_IDENTIFIER_NUMBER,
        ):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_HFS,
                identifier=bad_identifier,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetHFSFileEntryByPathSpec(bad_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        # There is no way to determine the file_entry.name without a location string
        # in the path_spec or retrieving the file_entry from its parent.

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/bogus.txt",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNone(file_entry)

        # Missing location paired with root identifier returns None.
        missing_with_root_identifier = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=file_system.ROOT_DIRECTORY_IDENTIFIER_NUMBER,
            location="/bogus.txt",
            parent=self._raw_path_spec,
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(missing_with_root_identifier)
        )
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(missing_with_root_identifier)
        )

    # TODO: add tests for GetHFSFileEntryByPathSpec function.

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testEdgeCasesAndErrors(self):
        """Tests HFSFileSystem error handling and GetHFSFileEntryByPathSpec."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        file_system.Open()

        identifier_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(identifier_path_spec))
        self.assertIsNotNone(
            file_system.GetHFSFileEntryByPathSpec(identifier_path_spec)
        )

        location_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        self.assertIsNotNone(file_system.GetHFSFileEntryByPathSpec(location_path_spec))

        with self.assertRaises(errors.PathSpecError):
            file_system.GetHFSFileEntryByPathSpec(types.SimpleNamespace())

        def _FailVolume(*_args):
            """Raises OSError."""
            raise OSError("hfs io error")

        file_system._fshfs_volume = types.SimpleNamespace(
            get_file_entry_by_path=_FailVolume,
            get_file_entry_by_identifier=_FailVolume,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(location_path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(location_path_spec)

    def testTimestamps(self):
        """Tests the HFS volume timestamp properties."""
        file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        file_system.Open()

        # Synthetic volume exposing HFS volume header timestamps.
        file_system._fshfs_volume = types.SimpleNamespace(
            get_creation_time_as_integer=lambda: 3650000000,
            get_modification_time_as_integer=lambda: 3650000001,
            get_backup_time_as_integer=lambda: 3650000002,
            get_checked_time_as_integer=lambda: 3650000003,
            close=lambda: None,
        )
        self.assertIsNotNone(file_system.creation_time)
        self.assertEqual(file_system.creation_time.timestamp, 3650000000)
        self.assertIsNotNone(file_system.modification_time)
        self.assertEqual(file_system.modification_time.timestamp, 3650000001)
        self.assertIsNotNone(file_system.backup_time)
        self.assertEqual(file_system.backup_time.timestamp, 3650000002)
        self.assertIsNotNone(file_system.last_checked_time)
        self.assertEqual(file_system.last_checked_time.timestamp, 3650000003)

        file_system._fshfs_volume = types.SimpleNamespace(
            get_backup_time_as_integer=lambda: 0,
            close=lambda: None,
        )
        self.assertIsNone(file_system.backup_time)
        self.assertIsNone(file_system.last_checked_time)


if __name__ == "__main__":
    unittest.main()
