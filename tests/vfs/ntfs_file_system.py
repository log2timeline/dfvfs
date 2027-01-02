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

        # Out-of-bounds, negative, and boolean mft_entry values return False/None
        # instead of raising OverflowError or BackEndError.
        for bad_mft in (-1, True, 1 << 31, 1 << 32):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_NTFS,
                mft_entry=bad_mft,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetNTFSFileEntryByPathSpec(bad_spec))

        # Invalid or out-of-range mft_attribute values return False/None
        # instead of crashing on name or GetParentFileEntry access.
        for bad_attr in (-1, True, 999, 1 << 32):
            bad_attr_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_NTFS,
                mft_attribute=bad_attr,
                mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_attr_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_attr_spec))
            self.assertIsNone(file_system.GetNTFSFileEntryByPathSpec(bad_attr_spec))

        # Directly constructed NTFSFileEntry guards invalid mft_attribute.
        valid_entry = file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_NTFS,
                mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
                parent=self._raw_path_spec,
            )
        )
        valid_entry.path_spec.mft_attribute = 999
        self.assertIsNone(valid_entry.name)
        self.assertIsNone(valid_entry.GetParentFileEntry())

        # In-bounds non-$FILE_NAME attribute index (0 = $STANDARD_INFORMATION)
        # returns None instead of raising OSError.
        valid_entry.path_spec.mft_attribute = 0
        self.assertIsNone(valid_entry.name)
        self.assertIsNone(valid_entry.GetParentFileEntry())

        # Embedded NUL bytes in location return False/None instead of ValueError.
        nul_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a\x00b",
            parent=self._raw_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(nul_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(nul_spec))
        self.assertIsNone(file_system.GetNTFSFileEntryByPathSpec(nul_spec))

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

    def testGetMetadataExtents(self):
        """Tests the GetMetadataExtents function."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        file_system.Open()

        metadata_extents = file_system.GetMetadataExtents()
        self.assertTrue(metadata_extents)
        self.assertTrue(
            all(
                entry_extent.extent_type == definitions.EXTENT_TYPE_FILE_SYSTEM_METADATA
                for entry_extent in metadata_extents
            )
        )
        offsets_and_sizes = {
            (entry_extent.offset, entry_extent.size)
            for entry_extent in metadata_extents
        }
        self.assertIn((0, 8192), offsets_and_sizes)
        self.assertIn((16384, 77824), offsets_and_sizes)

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

    def testTimestamps(self):
        """Tests the NTFS volume timestamp properties."""
        file_system = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        file_system.Open()

        self.assertIsNotNone(file_system.creation_time)
        self.assertEqual(
            file_system.creation_time.CopyToDateTimeStringISO8601(),
            "2019-08-31T10:22:59.0000000+00:00",
        )
        self.assertIsNotNone(file_system.modification_time)
        self.assertEqual(
            file_system.modification_time.CopyToDateTimeStringISO8601(),
            "2019-08-31T10:22:59.0000000+00:00",
        )

        # Unopened or failing $Volume retrieval returns None.
        unopened_fs = ntfs_file_system.NTFSFileSystem(
            self._resolver_context, self._ntfs_path_spec
        )
        self.assertIsNone(unopened_fs.creation_time)
        self.assertIsNone(unopened_fs.modification_time)


if __name__ == "__main__":
    unittest.main()
