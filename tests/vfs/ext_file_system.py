#!/usr/bin/env python3
"""Tests for the file system implementation using pyfsext."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import ext_file_system

from tests import test_lib as shared_test_lib


class EXTFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the EXT file entry."""

    # pylint: disable=protected-access

    _INODE_PASSWORD_TXT = 20

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._ext_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT, location="/", parent=self._raw_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/passwords.txt",
            inode=self._INODE_PASSWORD_TXT,
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/bogus.txt",
            parent=self._raw_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        # Out-of-bounds, negative, and boolean inodes do not wrap to valid inodes.
        for bad_inode in (
            -1,
            True,
            2.0,
            (1 << 32) + self._INODE_PASSWORD_TXT,
            (1 << 32) + file_system.ROOT_DIRECTORY_INODE_NUMBER,
        ):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_EXT,
                inode=bad_inode,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetEXTFileEntryByPathSpec(bad_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_PASSWORD_TXT,
            parent=self._raw_path_spec,
        )

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        # There is no way to determine the file_entry.name without a location string
        # in the path_spec or retrieving the file_entry from its parent.

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/passwords.txt",
            inode=self._INODE_PASSWORD_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/bogus.txt",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    # TODO: add tests for GetEXTFileEntryByPathSpec function.

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testErrorBranches(self):
        """Tests EXTFileSystem error handling."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        file_system.Open()

        with self.assertRaises(errors.PathSpecError):
            file_system.GetEXTFileEntryByPathSpec(types.SimpleNamespace())

        # FileEntryExistsByPathSpec and GetFileEntryByPathSpec agree when
        # root location is paired with a non-root or out-of-bounds inode.
        root_loc_bad_inode = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=999999,
            location="/",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(root_loc_bad_inode)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(root_loc_bad_inode)

        root_loc_file_inode = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            inode=self._INODE_PASSWORD_TXT,
            location="/",
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(root_loc_file_inode))
        file_entry = file_system.GetFileEntryByPathSpec(root_loc_file_inode)
        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        def _FailVolume(*_args):
            """Raises OSError."""
            raise OSError("ext io error")

        file_system._fsext_volume = types.SimpleNamespace(
            get_file_entry_by_path=_FailVolume,
            get_file_entry_by_inode=_FailVolume,
        )
        location_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(location_path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(location_path_spec)

    def testTimestamps(self):
        """Tests the EXT volume timestamp properties."""
        file_system = ext_file_system.EXTFileSystem(
            self._resolver_context, self._ext_path_spec
        )
        file_system.Open()

        self.assertIsNotNone(file_system.last_mount_time)
        self.assertEqual(
            file_system.last_mount_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:31+00:00",
        )
        self.assertIsNotNone(file_system.last_written_time)
        self.assertEqual(
            file_system.last_written_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:32+00:00",
        )
        self.assertIsNotNone(file_system.modification_time)
        self.assertEqual(
            file_system.modification_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:32+00:00",
        )

        # Synthetic volume exposing last consistency check time.
        file_system._fsext_volume = types.SimpleNamespace(
            get_last_consistency_check_time_as_integer=lambda: 1626962850,
            close=lambda: None,
        )
        self.assertIsNotNone(file_system.last_checked_time)
        self.assertEqual(
            file_system.last_checked_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:30+00:00",
        )


if __name__ == "__main__":
    unittest.main()
