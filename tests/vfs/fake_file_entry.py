#!/usr/bin/env python3
"""Tests for the fake file entry implementation."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_entry
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class FakeFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests for the fake file entry."""

    # pylint: disable=protected-access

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
        """Test the __init__ function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink
    # TODO: add tests for _GetSubFileEntries

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "testdir_fake")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context, self._file_system, path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.size)

    def testGetFileEntryByPathSpec(self):
        """Test the get a file entry by path specification functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObject(self):
        """Test the get file object functionality."""
        test_file = "/test_data/testdir_fake/file1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        file_data = file_object.read()
        self.assertEqual(file_data, b"FILE1")

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        # File entry added with default file_data=None opens as empty bytes.
        self._file_system.AddFileEntry("/empty_default.txt")
        empty_entry = self._file_system.GetFileEntryByPath("/empty_default.txt")
        empty_object = empty_entry.GetFileObject()
        self.assertEqual(empty_object.read(), b"")

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        test_file = "/test_data/testdir_fake/file1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "testdir_fake")

    def testIsFunctions(self):
        """Test the Is* functions."""
        test_file = "/test_data/testdir_fake/file1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertTrue(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        test_file = "/test_data/testdir_fake"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertTrue(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        test_file = "/test_data/testdir_fake/link1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertTrue(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertTrue(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testLink(self):
        """Test the link property functionality."""
        test_file = "/test_data/testdir_fake/link1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.link, "/test_data/testdir_fake/file1.txt")

    def testSubFileEntries(self):
        """Test the sub file entries iteration functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=self._test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 6)

        expected_sub_file_entry_names = [
            "file1.txt",
            "file2.txt",
            "file3.txt",
            "file4.txt",
            "file5.txt",
            "link1.txt",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(sorted(sub_file_entry_names), expected_sub_file_entry_names)

    def testDataStreams(self):
        """Test the data streams functionality."""
        test_file = "/test_data/testdir_fake/file1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        test_file = "/test_data/testdir_fake"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

        test_file = "/test_data/testdir_fake/link1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        test_file = "/test_data/testdir_fake/file1.txt"
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_file
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

    def testEdgeCasesAndErrors(self):
        """Tests FakeFileEntry error paths, missing location, and GetParentFileEntry."""
        # _GetDirectory on non-dir returns None; GetFileObject on dir raises OSError.
        file_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE,
            location="/test_data/testdir_fake/file1.txt",
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(file_path_spec)
        self.assertIsNone(file_entry._GetDirectory())
        self.assertIsNone(file_entry.GetFileObject(data_stream_name="ads"))

        directory_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/test_data/testdir_fake"
        )
        directory_entry = self._file_system.GetFileEntryByPathSpec(directory_path_spec)
        with self.assertRaises(OSError):
            directory_entry.GetFileObject()

        # Entry with location=None exercises None guards in _GetLink, GetFileObject,
        # and GetParentFileEntry.
        test_file_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context,
            self._file_system,
            types.SimpleNamespace(),
            file_entry_type="file",
        )
        self.assertEqual(test_file_entry._GetLink(), "")
        self.assertIsNone(test_file_entry.GetFileObject())
        self.assertIsNone(test_file_entry.GetParentFileEntry())

        # GetParentFileEntry on direct child of root ("/test_data") returns root.
        child_of_root = fake_file_entry.FakeFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAKE, location="/test_data"
            ),
        )
        parent = child_of_root.GetParentFileEntry()
        self.assertIsNotNone(parent)
        self.assertTrue(parent.IsRoot())

        # DirnamePath returning None returns None from GetParentFileEntry.
        none_directory_entry = fake_file_entry.FakeFileEntry(
            self._resolver_context,
            types.SimpleNamespace(DirnamePath=lambda _location: None),
            file_path_spec,
        )
        self.assertIsNone(none_directory_entry.GetParentFileEntry())

        # Sibling directories sharing a prefix ("/dir" vs "/dir2") do not leak.
        self._file_system.AddFileEntry(
            "/dir", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._file_system.AddFileEntry("/dir/inside.txt", file_data=b"in")
        self._file_system.AddFileEntry(
            "/dir2", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._file_system.AddFileEntry("/dir2/outside.txt", file_data=b"out")

        directory_entry = self._file_system.GetFileEntryByPath("/dir")
        self.assertEqual(
            [entry.name for entry in directory_entry.sub_file_entries], ["inside.txt"]
        )
        self.assertIs(self._file_system.FileEntryExistsByPath(None), False)

        # Regular file GetLinkedFileEntry() returns None without reading data.
        self.assertIsNone(file_entry.GetLinkedFileEntry())
        self.assertIsNone(file_entry._link)

        # Fast direct GetSubFileEntryByName lookup works for exact and insensitive.
        self.assertEqual(
            directory_entry.GetSubFileEntryByName("inside.txt").name, "inside.txt"
        )
        self.assertIsNone(directory_entry.GetSubFileEntryByName("INSIDE.TXT"))
        self.assertEqual(
            directory_entry.GetSubFileEntryByName(
                "INSIDE.TXT", case_sensitive=False
            ).name,
            "inside.txt",
        )


if __name__ == "__main__":
    unittest.main()
