#!/usr/bin/env python3
"""Tests for the file system implementation using pyfsntfs."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import ntfs_file_system

from tests import test_lib as shared_test_lib


class NTFSFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the NTFS file system."""

    # pylint: disable=protected-access

    _MFT_ENTRY_PASSWORDS_TXT = 66

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ntfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._ntfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=self._raw_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\bogus.txt",
            mft_entry=19,
            parent=self._raw_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        # There is no way to determine the file_entry.name without a location string
        # in the path_spec or retrieving the file_entry from its parent.

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\bogus.txt",
            mft_entry=19,
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    # TODO: add tests for GetNTFSFileEntryByPathSpec function.

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testErrorBranches(self):
        """Tests NTFSFileSystem error handling."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        file_system.Open()

        with self.assertRaises(errors.PathSpecError):
            file_system.GetNTFSFileEntryByPathSpec(types.SimpleNamespace())

        # FileEntryExistsByPathSpec and GetFileEntryByPathSpec agree when
        # root and non-root lookup fields conflict.
        missing_with_root_mft = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\nonexistent_file",
            mft_entry=5,
            parent=self._raw_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(missing_with_root_mft))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(missing_with_root_mft))

        root_loc_bad_mft = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\",
            mft_attribute=0,
            mft_entry=999999,
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(root_loc_bad_mft)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(root_loc_bad_mft)

        root_loc_file_mft = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\",
            mft_attribute=0,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(root_loc_file_mft))
        file_entry = file_system.GetFileEntryByPathSpec(root_loc_file_mft)
        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        def _FailVolume(*_args):
            """Raises OSError."""
            raise OSError("ntfs io error")

        file_system._fsntfs_volume = types.SimpleNamespace(
            get_file_entry_by_path=_FailVolume,
            get_file_entry=_FailVolume,
        )
        location_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(location_path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(location_path_spec)


if __name__ == "__main__":
    unittest.main()
