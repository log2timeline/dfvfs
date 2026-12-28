#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyfsntfs."""

import unittest

from dfvfs.file_io import ntfs_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory

from tests.file_io import test_lib


class NTFSFileTest(test_lib.NTFSImageFileTestCase):
    """Tests the NTFS file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ntfs.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            mft_attribute=1,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._os_path_spec,
        )
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        self._TestOpenCloseMFTEntry(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            parent=self._os_path_spec,
        )
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\a_directory\\another_file",
            mft_attribute=2,
            mft_entry=self._MFT_ENTRY_ANOTHER_FILE,
            parent=self._os_path_spec,
        )
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            mft_attribute=2,
            mft_entry=self._MFT_ENTRY_PASSWORDS_TXT,
            parent=self._os_path_spec,
        )
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        self._TestRead(file_object)

    def testReadADS(self):
        """Test the read functionality on an alternate data stream (ADS)."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            data_stream="$SDS",
            location="\\$Secure",
            mft_attribute=2,
            mft_entry=9,
            parent=self._os_path_spec,
        )
        file_object = ntfs_file_io.NTFSFile(self._resolver_context, path_spec)

        self._TestReadADS(file_object)

    def testEdgeCasesAndErrors(self):
        """Tests NTFSFile error handling and closed-state operations."""
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\passwords.txt",
            parent=self._os_path_spec,
        )
        closed_file = ntfs_file_io.NTFSFile(self._resolver_context, valid_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        # Missing file entry raises OSError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\missing.txt",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            ntfs_file_io.NTFSFile(self._resolver_context, missing_path_spec).Open()

        # Missing alternate data stream raises OSError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            data_stream="NONEXISTENT",
            location="\\passwords.txt",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            ntfs_file_io.NTFSFile(self._resolver_context, test_path_spec).Open()

        # Directory (no default data stream) raises OSError.
        directory_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            ntfs_file_io.NTFSFile(self._resolver_context, directory_path_spec).Open()

        # ADS get_offset / get_size delegation.
        data_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            data_stream="$SDS",
            location="\\$Secure",
            mft_attribute=2,
            mft_entry=9,
            parent=self._os_path_spec,
        )
        data_stream_file = ntfs_file_io.NTFSFile(
            self._resolver_context, data_stream_path_spec
        )
        data_stream_file.Open()
        try:
            self.assertGreater(data_stream_file.get_size(), 0)
            self.assertEqual(data_stream_file.get_offset(), 0)
            data_stream_file.seek(4)
            self.assertEqual(data_stream_file.get_offset(), 4)
            with self.assertRaises(OSError):
                data_stream_file.seek(1 << 64)
        finally:
            data_stream_file.close()

        # Embedded NUL in NTFS data_stream raises OSError instead of ValueError.
        nul_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            data_stream="ads\x00bad",
            location="\\$UpCase",
            parent=self._os_path_spec,
        )
        with self.assertRaises(OSError):
            ntfs_file_io.NTFSFile(self._resolver_context, nul_stream_path_spec).Open()


if __name__ == "__main__":
    unittest.main()
