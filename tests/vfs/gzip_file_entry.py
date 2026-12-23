#!/usr/bin/env python3
"""Tests for the file entry implementation using gzip."""

import gzip
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import gzip_file_entry
from dfvfs.vfs import gzip_file_system

from tests import test_lib as shared_test_lib


class GZIPFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests for the gzip file entry."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.gz"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._gzip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GZIP, parent=test_os_path_spec
        )

        self._file_system = gzip_file_system.GzipFileSystem(
            self._resolver_context, self._gzip_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = gzip_file_entry.GzipFileEntry(
            self._resolver_context, self._file_system, self._gzip_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testModificationTime(self):
        """Test the modification_time property."""
        file_entry = gzip_file_entry.GzipFileEntry(
            self._resolver_context, self._file_system, self._gzip_path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

        # RFC 1952: MTIME == 0 means no timestamp is available (None).
        zero_context = context.Context()
        parent_spec = fake_path_spec.FakePathSpec(location="/zero_mtime.gz")
        parent_file = fake_file_io.FakeFile(
            zero_context, parent_spec, gzip.compress(b"hello", mtime=0)
        )
        parent_file.Open()
        zero_context.CacheFileObject(parent_spec, parent_file)
        zero_gzip_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GZIP, parent=parent_spec
        )
        zero_fs = gzip_file_system.GzipFileSystem(zero_context, zero_gzip_spec)
        zero_fs.Open()
        try:
            self.assertFalse(zero_fs.FileEntryExistsByPathSpec(parent_spec))
            self.assertTrue(zero_fs.FileEntryExistsByPathSpec(zero_gzip_spec))
            zero_entry = zero_fs.GetFileEntryByPathSpec(zero_gzip_spec)
            self.assertIsNone(zero_entry.modification_time)
        finally:
            zero_context.Empty()

    def testSize(self):
        """Test the size property."""
        file_entry = gzip_file_entry.GzipFileEntry(
            self._resolver_context, self._file_system, self._gzip_path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 1247)

    def testGetFileEntryByPathSpec(self):
        """Test the get a file entry by path specification functionality."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)

        self.assertIsNotNone(file_entry)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNone(parent_file_entry)

    def testIsFunctions(self):
        """Test the Is* functions."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertTrue(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Test the sub file entries iteration functionality."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 0)

        expected_sub_file_entry_names = []

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(sorted(sub_file_entry_names), expected_sub_file_entry_names)

    def testDataStreams(self):
        """Test the data streams functionality."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._gzip_path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)


if __name__ == "__main__":
    unittest.main()
