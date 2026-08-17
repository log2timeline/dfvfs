#!/usr/bin/env python3
"""Tests for the file entry implementation using the zipfile."""

import io
import types
import unittest
import zipfile

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import zip_file_entry
from dfvfs.vfs import zip_file_system

from tests import test_lib as shared_test_lib


class ZIPFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the ZIP extracted file entry."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["zip", "syslog.zip"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._zip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        self._file_system = zip_file_system.ZipFileSystem(
            self._resolver_context, self._zip_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            self._zip_path_spec,
            is_virtual=True,
        )
        self.assertIsNotNone(file_entry)

    # TODO: add tests for _GetDirectory function.
    # TODO: add tests for _GetSubFileEntries

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testDataStreams(self):
        """Test the data_streams property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 1247)

    def testSubFileEntries(self):
        """Test the sub_file_entries property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_sub_file_entries, 2)

        self._assertSubFileEntries(file_entry, ["syslog", "wtmp.1"])

        # Test on a ZIP archive file without directories.
        test_path = self._GetTestFilePath(["zip", "without_directory.zip"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=test_os_path_spec
        )
        file_system = zip_file_system.ZipFileSystem(self._resolver_context, path_spec)
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self._assertSubFileEntries(file_entry, ["folder"])

        # The "folder" folder is a missing directory entry but should still be found
        # due to the files found inside the directory.
        sub_file_entry = next(file_entry.sub_file_entries)
        self.assertTrue(sub_file_entry.IsVirtual())
        self._assertSubFileEntries(sub_file_entry, ["syslog", "wtmp.1"])

        # Test entries whose archive paths normalize to the same dfVFS path.
        test_path = self._GetTestFilePath(["zip", "duplicate_paths.zip"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=test_os_path_spec
        )
        file_system = zip_file_system.ZipFileSystem(self._resolver_context, path_spec)
        file_system.Open()

        root_file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        testdir_file_entry = next(root_file_entry.sub_file_entries)
        file_entries = list(testdir_file_entry.sub_file_entries)

        self.assertEqual(len(file_entries), 2)
        self.assertEqual(
            [file_entry.path_spec.archive_path for file_entry in file_entries],
            ["/testdir/testfile", "testdir/testfile"],
        )

        file_contents = []
        for duplicate_file_entry in file_entries:
            file_object = duplicate_file_entry.GetFileObject()
            file_contents.append(file_object.read())

        self.assertEqual(file_contents, [b"absolute", b"relative"])

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "")

    # TODO: add tests for GetZipInfo function.

    def testIsAllocated(self):
        """Test the IsAllocated function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

    def testIsDevice(self):
        """Test the IsDevice function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

    def testIsDirectory(self):
        """Test the IsDirectory function."""
        # Test with an in-file directory.
        test_path = self._GetTestFilePath(["zip", "with_directory.zip"])
        self._SkipIfPathNotExists(test_path)

        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        zip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=os_path_spec
        )
        file_system = zip_file_system.ZipFileSystem(
            self._resolver_context, zip_path_spec
        )
        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/folder", parent=os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsVirtual())

        # Test with a virtual directory.
        test_path = self._GetTestFilePath(["zip", "without_directory.zip"])
        self._SkipIfPathNotExists(test_path)

        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        zip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=os_path_spec
        )
        file_system = zip_file_system.ZipFileSystem(
            self._resolver_context, zip_path_spec
        )
        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/folder", parent=os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsVirtual())

    def testIsFile(self):
        """Test the IsFile function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsFile())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsFile())

    def testIsLink(self):
        """Test the IsLink function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

    def testIsPipe(self):
        """Test the IsPipe function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

    def testIsRoot(self):
        """Test the IsRoot function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsRoot())

    def testIsSocket(self):
        """Test the IsSocket function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

    def testIsVirtual(self):
        """Test the IsVirtual function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsVirtual())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsVirtual())

    def testEdgeCasesAndGetZipInfo(self):
        """Tests _GetStatAttribute, GetZipInfo, GetParentFileEntry, and errors."""
        # Missing zip_info on non-virtual entry raises BackEndError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/nonexistent",
            parent=self._os_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            zip_file_entry.ZipFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        # _GetDirectory on regular file returns None, and _GetStatAttribute
        # extracts Unix mode from external_attr when create_system == 3.
        info = zipfile.ZipInfo("syslog")
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        info.file_size = 1247
        syslog_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        entry = zip_file_entry.ZipFileEntry(
            self._resolver_context, self._file_system, syslog_path_spec, zip_info=info
        )
        self.assertIsNone(entry._GetDirectory())
        stat_attribute = entry._GetStatAttribute()
        self.assertEqual(stat_attribute.mode, 0o644)

        # Virtual root entry: modification_time, GetParentFileEntry, GetZipInfo.
        root_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            self._zip_path_spec,
            is_root=True,
            is_virtual=True,
        )
        self.assertIsNone(root_entry.modification_time)
        self.assertIsNone(root_entry.GetParentFileEntry())
        self.assertIsNone(root_entry.GetZipInfo())

        # name with bytes location (valid and invalid UTF-8).
        bytes_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        bytes_path_spec.location = b"/syslog"
        bytes_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context, self._file_system, bytes_path_spec, is_virtual=True
        )
        self.assertEqual(bytes_entry.name, "syslog")

        bytes_path_spec.location = b"/\xff"
        self.assertIsNone(bytes_entry.name)

        # location=None for GetParentFileEntry and GetZipInfo.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="/syslog",
            parent=self._os_path_spec,
        )
        test_path_spec.location = None
        test_file_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            test_path_spec,
            is_virtual=True,
        )
        self.assertIsNone(test_file_entry.GetParentFileEntry())
        with self.assertRaises(errors.PathSpecError):
            test_file_entry.GetZipInfo()

        # Invalid location, valid lookup, and missing lookup in GetZipInfo.
        invalid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP,
            location="syslog",
            parent=self._os_path_spec,
        )
        invalid_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            invalid_path_spec,
            is_virtual=True,
        )
        with self.assertRaises(errors.PathSpecError):
            invalid_entry.GetZipInfo()

        virtual_syslog = zip_file_entry.ZipFileEntry(
            self._resolver_context, self._file_system, syslog_path_spec, is_virtual=True
        )
        self.assertIsNotNone(virtual_syslog.GetZipInfo())

        virtual_missing = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            missing_path_spec,
            is_virtual=True,
        )
        self.assertIsNone(virtual_missing.GetZipInfo())

        # Non-root GetParentFileEntry using with_directory.zip and
        # without_directory.zip.
        for zip_name, expect_virtual in (
            ("with_directory.zip", False),
            ("without_directory.zip", True),
        ):
            test_path = self._GetTestFilePath(["zip", zip_name])
            self._SkipIfPathNotExists(test_path)
            os_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=test_path
            )
            file_system = zip_file_system.ZipFileSystem(
                self._resolver_context,
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_ZIP, location="/", parent=os_path_spec
                ),
            )
            file_system.Open()
            nested_entry = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_ZIP,
                    location="/folder/syslog",
                    parent=os_path_spec,
                )
            )
            parent = nested_entry.GetParentFileEntry()
            self.assertIsNotNone(parent)
            self.assertEqual(parent.name, "folder")
            self.assertEqual(parent.IsVirtual(), expect_virtual)
            if not expect_virtual:
                self.assertIsNotNone(file_system.GetZipInfoByPathSpec(parent.path_spec))

            # Non-normalized "/." and "/folder/sub/.." locations report
            # normalized names and parents.
            dot_root = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_ZIP,
                    location="/.",
                    parent=os_path_spec,
                )
            )
            self.assertIsNotNone(dot_root)
            self.assertEqual(dot_root.name, "")
            self.assertIsNone(dot_root.GetParentFileEntry())

            dotdot_entry = file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_ZIP,
                    location="/folder/sub/..",
                    parent=os_path_spec,
                )
            )
            self.assertIsNotNone(dotdot_entry)
            self.assertEqual(dotdot_entry.name, "folder")
            dotdot_parent = dotdot_entry.GetParentFileEntry()
            self.assertIsNotNone(dotdot_parent)
            self.assertTrue(dotdot_parent.IsRoot())

        # Invalid/zeroed DOS date_time tuple returns None instead of ValueError.
        bad_date_zip_info = types.SimpleNamespace(
            create_system=0,
            date_time=(1980, 0, 0, 0, 0, 0),
            external_attr=0,
            file_size=0,
            is_dir=lambda: False,
        )
        bad_date_entry = zip_file_entry.ZipFileEntry(
            self._resolver_context,
            self._file_system,
            syslog_path_spec,
            zip_info=bad_date_zip_info,
        )
        self.assertIsNone(bad_date_entry.modification_time)

        # Colliding regular file '/foo' and child '/foo/bar': GetParentFileEntry
        # returns the directory '/foo/' instead of the regular file '/foo'.
        collide_buffer = io.BytesIO()
        with zipfile.ZipFile(collide_buffer, mode="w") as archive:
            archive.writestr("foo", b"data")
            archive.writestr("foo/bar", b"hi")

        collide_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/collide.zip"
        )
        collide_io = fake_file_io.FakeFile(
            self._resolver_context, collide_parent, collide_buffer.getvalue()
        )
        collide_io.Open()
        self._resolver_context.CacheFileObject(collide_parent, collide_io)
        collide_fs = zip_file_system.ZipFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_ZIP, location="/", parent=collide_parent
            ),
        )
        collide_fs.Open()
        bar_entry = collide_fs.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_ZIP,
                location="/foo/bar",
                parent=collide_parent,
            )
        )
        bar_parent = bar_entry.GetParentFileEntry()
        self.assertIsNotNone(bar_parent)
        self.assertTrue(bar_parent.IsDirectory())
        self.assertEqual(bar_parent.path_spec.location, "/foo/")


if __name__ == "__main__":
    unittest.main()
