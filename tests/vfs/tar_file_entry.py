#!/usr/bin/env python3
"""Tests for the file entry implementation using the tarfile."""

import io
import tarfile
import unittest

from dfdatetime import posix_time as dfdatetime_posix_time

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import tar_file_entry
from dfvfs.vfs import tar_file_system

from tests import test_lib as shared_test_lib


class TARFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the TAR extracted file entry."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["tar", "syslog.tar"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        self._file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Test the __init__ function."""
        file_entry = tar_file_entry.TARFileEntry(
            self._resolver_context, self._file_system, self._tar_path_spec
        )
        self.assertIsNotNone(file_entry)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 5000)
        self.assertEqual(stat_attribute.mode, 0o400)
        self.assertEqual(stat_attribute.owner_identifier, 151107)
        self.assertEqual(stat_attribute.size, 1247)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries

    def testSubFileEntriesWithDuplicatePaths(self):
        """Tests sub file entries with colliding normalized paths."""
        test_path = self._GetTestFilePath(["tar", "duplicate_paths.tar"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=test_os_path_spec
        )
        file_system = tar_file_system.TARFileSystem(self._resolver_context, path_spec)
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

    def testModificationTime(self):
        """Test the modification_time property."""
        file_entry = tar_file_entry.TARFileEntry(
            self._resolver_context, self._file_system, self._tar_path_spec
        )
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

        # PAX non-finite float timestamps return None instead of crashing.
        for bad_mtime in (float("nan"), float("inf"), float("-inf")):
            info = tarfile.TarInfo("bad_time")
            info.mtime = bad_mtime
            entry = tar_file_entry.TARFileEntry(
                self._resolver_context,
                self._file_system,
                self._tar_path_spec,
                tar_info=info,
            )
            self.assertIsNone(entry.modification_time)

        # Whole-second PAX float returns integer PosixTime.
        whole_info = tarfile.TarInfo("whole_time")
        whole_info.mtime = 1700000000.0
        whole_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            self._tar_path_spec,
            tar_info=whole_info,
        )
        whole_time = whole_entry.modification_time
        self.assertIsInstance(whole_time, dfdatetime_posix_time.PosixTime)
        self.assertIsInstance(whole_time.timestamp, int)
        self.assertEqual(whole_time.timestamp, 1700000000)

        # Fractional PAX float returns PosixTimeInNanoseconds.
        frac_info = tarfile.TarInfo("frac_time")
        frac_info.mtime = 1700000000.5
        frac_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            self._tar_path_spec,
            tar_info=frac_info,
        )
        frac_time = frac_entry.modification_time
        self.assertIsInstance(frac_time, dfdatetime_posix_time.PosixTimeInNanoseconds)
        self.assertEqual(frac_time.timestamp, 1700000000500000000)

    def testName(self):
        """Test the name property."""
        file_entry = tar_file_entry.TARFileEntry(
            self._resolver_context, self._file_system, self._tar_path_spec
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

    def testSize(self):
        """Test the size property."""
        file_entry = tar_file_entry.TARFileEntry(
            self._resolver_context, self._file_system, self._tar_path_spec
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 1247)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)
        self.assertEqual(parent_file_entry.name, "")

    # TODO: add tests for GetTARInfo

    def testIsAllocated(self):
        """Test the IsAllocated function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsAllocated())

    def testIsDevice(self):
        """Test the IsDevice function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsDevice())

    def testIsDirectory(self):
        """Test the IsDirectory function."""
        # Test with an in-file directory.
        test_path = self._GetTestFilePath(["tar", "with_directory.tar"])
        self._SkipIfPathNotExists(test_path)

        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=os_path_spec
        )
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, tar_path_spec
        )
        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsVirtual())

        # Test with a virtual directory.
        test_path = self._GetTestFilePath(["tar", "without_directory.tar"])
        self._SkipIfPathNotExists(test_path)

        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=os_path_spec
        )
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, tar_path_spec
        )
        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsVirtual())

    def testIsFile(self):
        """Test the IsFile function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsFile())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsFile())

    def testIsLink(self):
        """Test the IsLink function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsLink())

    def testIsPipe(self):
        """Test the IsPipe function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsPipe())

    def testIsRoot(self):
        """Test the IsRoot function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsRoot())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsRoot())

    def testIsSocket(self):
        """Test the IsSocket function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsSocket())

    def testIsVirtual(self):
        """Test the IsVirtual function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertFalse(file_entry.IsVirtual())

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsVirtual())

    def testSubFileEntries(self):
        """Test the sub file entries iteration functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self._assertSubFileEntries(file_entry, ["syslog"])

        # Test on a tar file without directories.
        test_path = self._GetTestFilePath(["tar", "without_directory.tar"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=test_os_path_spec
        )
        file_system = tar_file_system.TARFileSystem(self._resolver_context, path_spec)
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

    def testDataStreams(self):
        """Test the data streams functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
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
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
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
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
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

    def testSpecialTypesAndEdgeCases(self):
        """Tests special TAR entry types, GetTARInfo, and edge cases."""
        # Missing tar_info on non-virtual entry raises BackEndError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/nonexistent",
            parent=self._os_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            tar_file_entry.TARFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        # Synthetic TarInfo entry types: symlink, hardlink, chr, blk, fifo.
        for tar_type, expected_type in (
            (tarfile.SYMTYPE, definitions.FILE_ENTRY_TYPE_LINK),
            (tarfile.LNKTYPE, definitions.FILE_ENTRY_TYPE_LINK),
            (tarfile.CHRTYPE, definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE),
            (tarfile.BLKTYPE, definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE),
            (tarfile.FIFOTYPE, definitions.FILE_ENTRY_TYPE_PIPE),
        ):
            info = tarfile.TarInfo("special")
            info.type = tar_type
            info.linkname = "target_file"
            entry = tar_file_entry.TARFileEntry(
                self._resolver_context,
                self._file_system,
                self._tar_path_spec,
                tar_info=info,
            )
            self.assertEqual(entry.entry_type, expected_type)
            self.assertIsNone(entry._GetDirectory())
            if tar_type == tarfile.SYMTYPE:
                self.assertEqual(entry._GetLink(), "target_file")

        # Virtual entry modification_time is None.
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        root_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            root_path_spec,
            is_root=True,
            is_virtual=True,
        )
        self.assertIsNone(root_entry.modification_time)
        self.assertIsNone(root_entry.GetParentFileEntry())
        self.assertIsNone(root_entry.GetTARInfo())

        # name with bytes location (valid and invalid UTF-8).
        bytes_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        bytes_path_spec.location = b"/syslog"
        bytes_entry = tar_file_entry.TARFileEntry(
            self._resolver_context, self._file_system, bytes_path_spec, is_virtual=True
        )
        self.assertEqual(bytes_entry.name, "syslog")

        bytes_path_spec.location = b"/\xff"
        self.assertIsNone(bytes_entry.name)

        # GetParentFileEntry with location=None and nested non-root parent.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        test_path_spec.location = None
        test_file_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            test_path_spec,
            is_virtual=True,
        )
        self.assertIsNone(test_file_entry.GetParentFileEntry())
        with self.assertRaises(errors.PathSpecError):
            test_file_entry.GetTARInfo()

        # GetTARInfo with invalid location, valid member, and missing member.
        invalid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="syslog", parent=self._os_path_spec
        )
        invalid_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            invalid_path_spec,
            is_virtual=True,
        )
        with self.assertRaises(errors.PathSpecError):
            invalid_entry.GetTARInfo()

        virtual_syslog = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            self._tar_path_spec,
            is_virtual=True,
        )
        self.assertIsNotNone(virtual_syslog.GetTARInfo())

        virtual_missing = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            missing_path_spec,
            is_virtual=True,
        )
        self.assertIsNone(virtual_missing.GetTARInfo())

        # Non-root GetParentFileEntry using with_directory.tar.
        test_path = self._GetTestFilePath(["tar", "with_directory.tar"])
        self._SkipIfPathNotExists(test_path)
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR, location="/", parent=os_path_spec
            ),
        )
        file_system.Open()
        nested_entry = file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/folder/syslog",
                parent=os_path_spec,
            )
        )
        parent = nested_entry.GetParentFileEntry()
        self.assertIsNotNone(parent)
        self.assertEqual(parent.name, "folder")
        self.assertFalse(parent.IsVirtual())

        # Non-root virtual GetParentFileEntry using without_directory.tar.
        test_path = self._GetTestFilePath(["tar", "without_directory.tar"])
        self._SkipIfPathNotExists(test_path)
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        virtual_file_system = tar_file_system.TARFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR, location="/", parent=os_path_spec
            ),
        )
        virtual_file_system.Open()
        nested_entry = virtual_file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/folder/syslog",
                parent=os_path_spec,
            )
        )
        parent = nested_entry.GetParentFileEntry()
        self.assertIsNotNone(parent)
        self.assertEqual(parent.name, "folder")
        self.assertTrue(parent.IsVirtual())

        # Non-normalized "/." and "/folder/sub/.." locations report normalized
        # names and parents instead of returning self or child entries.
        dot_root = virtual_file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/.",
                parent=os_path_spec,
            )
        )
        self.assertIsNotNone(dot_root)
        self.assertEqual(dot_root.name, "")
        self.assertIsNone(dot_root.GetParentFileEntry())

        dotdot_entry = virtual_file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/folder/sub/..",
                parent=os_path_spec,
            )
        )
        self.assertIsNotNone(dotdot_entry)
        self.assertEqual(dotdot_entry.name, "folder")
        dotdot_parent = dotdot_entry.GetParentFileEntry()
        self.assertIsNotNone(dotdot_parent)
        self.assertTrue(dotdot_parent.IsRoot())

        # TAR hardlink and symlink GetLinkedFileEntry and duplicate last-wins.
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w") as archive:
            first_info = tarfile.TarInfo("dir/target.txt")
            first_info.size = 5
            archive.addfile(first_info, io.BytesIO(b"first"))

            second_info = tarfile.TarInfo("dir/target.txt")
            second_info.size = 6
            archive.addfile(second_info, io.BytesIO(b"second"))

            sym_info = tarfile.TarInfo("dir/sym")
            sym_info.type = tarfile.SYMTYPE
            sym_info.linkname = "target.txt"
            archive.addfile(sym_info)

            hard_info = tarfile.TarInfo("hard")
            hard_info.type = tarfile.LNKTYPE
            hard_info.linkname = "dir/target.txt"
            archive.addfile(hard_info)

        fake_tar_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/links.tar"
        )
        fake_tar_io = fake_file_io.FakeFile(
            self._resolver_context, fake_tar_parent, tar_buffer.getvalue()
        )
        fake_tar_io.Open()
        self._resolver_context.CacheFileObject(fake_tar_parent, fake_tar_io)
        links_fs = tar_file_system.TARFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR, location="/", parent=fake_tar_parent
            ),
        )
        links_fs.Open()
        target_entry = links_fs.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/dir/target.txt",
                parent=fake_tar_parent,
            )
        )
        self.assertEqual(target_entry.GetFileObject().read(), b"second")

        sym_entry = links_fs.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/dir/sym",
                parent=fake_tar_parent,
            )
        )
        self.assertEqual(sym_entry.GetLinkedFileEntry().name, "target.txt")

        hard_entry = links_fs.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/hard",
                parent=fake_tar_parent,
            )
        )
        self.assertEqual(hard_entry.GetLinkedFileEntry().name, "target.txt")

        # TARFileEntry._GetStatAttribute masks high file-type bits in mode.
        masked_info = tarfile.TarInfo("masked")
        masked_info.mode = 0o100644
        masked_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            self._tar_path_spec,
            tar_info=masked_info,
        )
        self.assertEqual(masked_entry._GetStatAttribute().mode, 0o644)

        # Colliding regular file '/foo' and child '/foo/bar': GetParentFileEntry
        # returns the directory '/foo/' instead of the regular file '/foo'.
        collide_buffer = io.BytesIO()
        with tarfile.open(fileobj=collide_buffer, mode="w") as archive:
            foo_file = tarfile.TarInfo("foo")
            foo_file.size = 4
            archive.addfile(foo_file, io.BytesIO(b"data"))

            bar_file = tarfile.TarInfo("foo/bar")
            bar_file.size = 2
            archive.addfile(bar_file, io.BytesIO(b"hi"))

        collide_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/collide.tar"
        )
        collide_io = fake_file_io.FakeFile(
            self._resolver_context, collide_parent, collide_buffer.getvalue()
        )
        collide_io.Open()
        self._resolver_context.CacheFileObject(collide_parent, collide_io)
        collide_fs = tar_file_system.TARFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR, location="/", parent=collide_parent
            ),
        )
        collide_fs.Open()
        bar_entry = collide_fs.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location="/foo/bar",
                parent=collide_parent,
            )
        )
        bar_parent = bar_entry.GetParentFileEntry()
        self.assertIsNotNone(bar_parent)
        self.assertTrue(bar_parent.IsDirectory())
        self.assertEqual(bar_parent.path_spec.location, "/foo/")

        # Regular file with non-empty linkname returns None from GetLinkedFileEntry.
        reg_with_linkname = tarfile.TarInfo("reg_fake_link")
        reg_with_linkname.type = tarfile.REGTYPE
        reg_with_linkname.linkname = "syslog"
        reg_entry = tar_file_entry.TARFileEntry(
            self._resolver_context,
            self._file_system,
            self._tar_path_spec,
            tar_info=reg_with_linkname,
        )
        self.assertFalse(reg_entry.IsLink())
        self.assertIsNone(reg_entry.GetLinkedFileEntry())


if __name__ == "__main__":
    unittest.main()
