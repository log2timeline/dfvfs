#!/usr/bin/env python3
"""Tests for the operating system file entry implementation."""

import ntpath
import os
import stat
import tempfile
import types
import unittest

import pysmdev

from dfdatetime import posix_time as dfdatetime_posix_time

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import os_attribute
from dfvfs.vfs import os_file_entry
from dfvfs.vfs import os_file_system

from tests import test_lib as shared_test_lib


class OSFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the operating system file entry."""

    # pylint: disable=protected-access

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
        """Test the __init__ function."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        # Note that on some platforms this file can have extended attributes.
        self.assertGreaterEqual(len(file_entry._attributes), 0)

        if len(file_entry._attributes) > 1:
            attribute = file_entry._attributes[1]
            self.assertIsNotNone(attribute)
            self.assertIsInstance(attribute.name, str)

    # TODO: add tests for _GetDirectory
    # TODO: add tests for _GetLink

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertIsNotNone(stat_attribute.group_identifier)
        self.assertIsNotNone(stat_attribute.inode_number)
        self.assertIsNotNone(stat_attribute.mode)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertIsNotNone(stat_attribute.owner_identifier)
        self.assertEqual(stat_attribute.size, 6)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    # TODO: add tests for _GetSubFileEntries

    def testAccessTime(self):
        """Test the access_time property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Test the change_time property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        # Not all operating systems provide a change time.
        _ = file_entry.change_time

    def testCreationTime(self):
        """Test the creation_time property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        # Not all operating systems provide a creation time.
        _ = file_entry.creation_time

    @unittest.skipUnless(hasattr(os, "statx"), "missing os.statx()")
    def testCreationTimeWithStatx(self):
        """Test the creation_time property with os.statx()."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )
        self.assertIsNotNone(file_entry)

        # pylint: disable=no-member
        statx_result = os.statx(
            self._os_path_spec.location, os.STATX_BTIME, follow_symlinks=False
        )
        if statx_result.stx_btime_ns is None:
            self.skipTest("creation time not supported by file system")

        creation_time = file_entry.creation_time
        self.assertIsNotNone(creation_time)
        self.assertEqual(creation_time.timestamp, statx_result.stx_btime_ns)

    def testCreationTimeWithStatxStub(self):
        """Test the creation_time property with a stub of os.statx()."""
        statx_calls = []
        statx_results = []

        def _Statx(path, mask, follow_symlinks=True):
            """Returns the next test result or raises OSError if there is none."""
            statx_calls.append((path, mask, follow_symlinks))
            if not statx_results:
                raise OSError("denied")
            return types.SimpleNamespace(stx_btime_ns=statx_results.pop())

        missing = object()
        original_values = {
            name: getattr(os, name, missing) for name in ("STATX_BTIME", "statx")
        }
        original_os_is_windows = os_file_entry.OSFileEntry._OS_IS_WINDOWS
        try:
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = False
            setattr(os, "STATX_BTIME", 0x800)
            setattr(os, "statx", _Statx)

            for results, expected_timestamp in (
                ([1700000000123456789], 1700000000123456789),
                ([None], None),
                ([], None),
            ):
                statx_calls.clear()
                statx_results[:] = results

                file_entry = os_file_entry.OSFileEntry(
                    self._resolver_context, self._file_system, self._os_path_spec
                )
                # Remove st_birthtime, which is provided by some platforms.
                file_entry._stat_info = types.SimpleNamespace()

                creation_time = file_entry.creation_time
                if expected_timestamp is None:
                    self.assertIsNone(creation_time)
                else:
                    self.assertEqual(creation_time.timestamp, expected_timestamp)

                # The result, including None, is cached.
                self.assertIs(file_entry.creation_time, creation_time)
                self.assertEqual(
                    statx_calls, [(self._os_path_spec.location, 0x800, False)]
                )

        finally:
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = original_os_is_windows
            for name, value in original_values.items():
                if value is missing:
                    delattr(os, name)
                else:
                    setattr(os, name, value)

    def testModificationTime(self):
        """Test the modification_time property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testName(self):
        """Test the name property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "testdir_os")

        # Non-normalized "." and ".." locations normalize before BasenamePath.
        dot_path = os.path.join(self._os_path_spec.location, ".")
        dot_entry = self._file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=dot_path
            )
        )
        self.assertIsNotNone(dot_entry)
        self.assertEqual(dot_entry.name, "testdir_os")

        dotdot_path = os.path.join(self._os_path_spec.location, "subdir1", "..")
        dotdot_entry = self._file_system.GetFileEntryByPathSpec(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=dotdot_path
            )
        )
        self.assertIsNotNone(dotdot_entry)
        self.assertEqual(dotdot_entry.name, "testdir_os")

        if os.path.sep == "/":
            root_dot_entry = self._file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location="/."
                )
            )
            self.assertIsNotNone(root_dot_entry)
            self.assertEqual(root_dot_entry.name, "")

    def testSize(self):
        """Test the size property."""
        file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, self._os_path_spec
        )

        self.assertIsNotNone(file_entry)
        # The size of a directory differs per operating system.
        _ = file_entry.size

    def testGetFileEntryByPathSpec(self):
        """Test the get a file entry by path specification functionality."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._os_path_spec)

        self.assertIsNotNone(file_entry)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        with tempfile.TemporaryDirectory() as temp_path:
            temp_path = os.path.realpath(temp_path)
            link_directory = os.path.join(temp_path, "d")
            other_directory = os.path.join(temp_path, "cwd")
            os.mkdir(link_directory)
            os.mkdir(other_directory)

            target_path = os.path.join(link_directory, "target")
            with open(target_path, "wb") as file_object:
                file_object.write(b"real")

            with open(os.path.join(other_directory, "target"), "wb") as file_object:
                file_object.write(b"cwd-file")

            link_path = os.path.join(link_directory, "l")
            try:
                os.symlink("target", link_path)
            except (AttributeError, NotImplementedError, OSError):
                self.skipTest("symbolic links not supported")

            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=link_path
            )
            file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
            self.assertIsNotNone(file_entry)

            original_cwd = os.getcwd()
            os.chdir(other_directory)
            try:
                self.assertEqual(file_entry._GetLink(), target_path)

                linked_file_entry = file_entry.GetLinkedFileEntry()
            finally:
                os.chdir(original_cwd)

            self.assertIsNotNone(linked_file_entry)
            self.assertEqual(linked_file_entry.path_spec.location, target_path)

            # Symlink traversing <directory_symlink>/.. resolves intermediate
            # directory symlinks instead of collapsing lexically.
            safe_dir = os.path.join(temp_path, "safe")
            safe_inner = os.path.join(safe_dir, "inner")
            os.makedirs(safe_inner)
            safe_target = os.path.join(safe_dir, "target")
            with open(safe_target, "wb") as file_object:
                file_object.write(b"safe")

            sub_dir = os.path.join(temp_path, "sub")
            os.mkdir(sub_dir)
            os.symlink(safe_inner, os.path.join(sub_dir, "deep"))
            dotdot_link = os.path.join(sub_dir, "dotdot_link")
            os.symlink("deep/../target", dotdot_link)
            parent_dotdot_link = os.path.join(sub_dir, "parent_dotdot_link")
            os.symlink("deep/..", parent_dotdot_link)

            dotdot_entry = self._file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=dotdot_link
                )
            )
            self.assertEqual(dotdot_entry._GetLink(), safe_target)
            dotdot_linked = dotdot_entry.GetLinkedFileEntry()
            self.assertIsNotNone(dotdot_linked)
            self.assertEqual(dotdot_linked.path_spec.location, safe_target)

            parent_dotdot_entry = self._file_system.GetFileEntryByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=parent_dotdot_link
                )
            )
            self.assertEqual(parent_dotdot_entry._GetLink(), safe_dir)

            # Simulate Windows ntpath.realpath() which calls normpath() first
            # and would lexically collapse '<symlink>/..' if '..' were passed.
            original_os_is_windows = resolver.Resolver._OS_IS_WINDOWS
            original_realpath = os.path.realpath
            resolver.Resolver._OS_IS_WINDOWS = True
            os.path.realpath = lambda path: original_realpath(os.path.normpath(path))
            try:
                win_dotdot_entry = self._file_system.GetFileEntryByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS, location=dotdot_link
                    )
                )
                self.assertEqual(win_dotdot_entry._GetLink(), safe_target)
                win_parent_entry = self._file_system.GetFileEntryByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS, location=parent_dotdot_link
                    )
                )
                self.assertEqual(win_parent_entry._GetLink(), safe_dir)
                self.assertEqual(
                    resolver.Resolver._StripWindowsExtendedPrefix(
                        "\\\\?\\C:\\Users\\test\\file.txt"
                    ),
                    "C:\\Users\\test\\file.txt",
                )
                self.assertEqual(
                    resolver.Resolver._StripWindowsExtendedPrefix(
                        "\\\\?\\UNC\\server\\share\\file.txt"
                    ),
                    "\\\\server\\share\\file.txt",
                )
                self.assertEqual(
                    resolver.Resolver._StripWindowsExtendedPrefix(
                        "\\\\?\\Volume{1234}\\file.txt"
                    ),
                    "\\\\?\\Volume{1234}\\file.txt",
                )
            finally:
                resolver.Resolver._OS_IS_WINDOWS = original_os_is_windows
                os.path.realpath = original_realpath

            # Mounted symlink traversing <outside_directory_symlink>/.. cannot hide a
            # mount escape behind lexical '..' collapse.
            mount_root = os.path.join(temp_path, "mount_root")
            outside_dir = os.path.join(temp_path, "outside")
            outside_inner = os.path.join(outside_dir, "inner")
            os.makedirs(os.path.join(mount_root, "sub"))
            os.makedirs(outside_inner)
            with open(os.path.join(outside_dir, "secret.txt"), "wb") as file_object:
                file_object.write(b"secret")
            os.symlink(outside_inner, os.path.join(mount_root, "sub", "escape"))
            os.symlink(
                "escape/../secret.txt",
                os.path.join(mount_root, "sub", "escape_link"),
            )

            mount_target_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=mount_root
            )
            self._resolver_context.RegisterMountPoint("SYM_MNT", mount_target_spec)
            try:
                mount_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_MOUNT, identifier="SYM_MNT"
                )
                mounted_sub_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS,
                    location=f"{os.path.sep:s}sub",
                    parent=mount_spec,
                )
                mounted_sub_entry = self._file_system.GetFileEntryByPathSpec(
                    mounted_sub_spec
                )
                self.assertIsNotNone(mounted_sub_entry)
                mounted_link_entry = mounted_sub_entry.GetSubFileEntryByName(
                    "escape_link"
                )
                self.assertIsNotNone(mounted_link_entry)
                with self.assertRaises(errors.AccessError):
                    mounted_link_entry.GetLinkedFileEntry()
            finally:
                self._resolver_context.DeregisterMountPoint("SYM_MNT")

            # Simulate Windows os.readlink() returning an extended-length
            # '\\?\' path for a mounted chained symlink.
            win_mount_root = "C:\\Users\\RUNNER~1\\mount_root"
            win_chain_a = "C:\\Users\\runneradmin\\mount_root\\safe\\chain_a"
            win_chain_b_link = "\\\\?\\C:\\Users\\RUNNER~1\\mount_root\\safe\\chain_b"
            fake_win_path = types.SimpleNamespace(
                sep="\\",
                altsep="/",
                basename=ntpath.basename,
                commonpath=ntpath.commonpath,
                dirname=ntpath.dirname,
                islink=lambda path: path.endswith(("chain_a", "chain_b")),
                join=ntpath.join,
                realpath=lambda path: path.replace("RUNNER~1", "runneradmin"),
                relpath=ntpath.relpath,
                split=ntpath.split,
                splitdrive=ntpath.splitdrive,
            )
            fake_win_os = types.SimpleNamespace(
                path=fake_win_path,
                readlink=lambda _path: win_chain_b_link,
                lstat=lambda _path: types.SimpleNamespace(st_mode=stat.S_IFLNK | 0o777),
            )
            win_mount_target_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=os.path.sep
            )
            win_mount_target_spec.location = win_mount_root
            self._resolver_context.RegisterMountPoint("WIN_MNT", win_mount_target_spec)
            original_resolver_windows = resolver.Resolver._OS_IS_WINDOWS
            original_entry_windows = os_file_entry.OSFileEntry._OS_IS_WINDOWS
            original_resolver_os = resolver.os
            original_entry_os = os_file_entry.os
            resolver.Resolver._OS_IS_WINDOWS = True
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = False
            resolver.os = fake_win_os
            os_file_entry.os = fake_win_os
            try:
                win_mount_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_MOUNT, identifier="WIN_MNT"
                )
                win_chain_entry = os_file_entry.OSFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS,
                        location="\\safe\\chain_a",
                        parent=win_mount_spec,
                    ),
                    resolved_location=win_chain_a,
                )
                sep = self._file_system.PATH_SEPARATOR
                self.assertEqual(
                    win_chain_entry._GetLink(), f"{sep:s}safe{sep:s}chain_b"
                )
            finally:
                resolver.Resolver._OS_IS_WINDOWS = original_resolver_windows
                os_file_entry.OSFileEntry._OS_IS_WINDOWS = original_entry_windows
                resolver.os = original_resolver_os
                os_file_entry.os = original_entry_os
                self._resolver_context.DeregisterMountPoint("WIN_MNT")

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        # Non-string location does not crash OSFileEntry initialization.
        non_str_entry = os_file_entry.OSFileEntry(
            self._resolver_context,
            self._file_system,
            types.SimpleNamespace(location=123),
        )
        self.assertIsNone(non_str_entry._stat_info)

        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "testdir_os")

    def testIsFunctions(self):
        """Test the Is* functions."""
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Test the sub file entries iteration functionality."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._os_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 6)

        expected_sub_file_entry_names = [
            "file1.txt",
            "file2.txt",
            "file3.txt",
            "file4.txt",
            "file5.txt",
            "subdir1",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(sorted(sub_file_entry_names), expected_sub_file_entry_names)

        # Embedded NUL byte in name returns None instead of raising ValueError.
        self.assertIsNone(file_entry.GetSubFileEntryByName("file1\x00.txt"))
        self.assertEqual(
            file_entry.GetSubFileEntryByName("file1.txt").name, "file1.txt"
        )

    def testDataStreams(self):
        """Test the data streams functionality."""
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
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
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream_name = ""
        data_stream = file_entry.GetDataStream(data_stream_name)
        self.assertIsNotNone(data_stream)
        self.assertEqual(data_stream.name, data_stream_name)

        data_stream = file_entry.GetDataStream("bogus")
        self.assertIsNone(data_stream)

    def testEntryTypesAndEdgeCases(self):
        """Tests special entry types, timestamps, attributes, and edge cases."""
        # Non-existent path triggers OSError from os.lstat -> _stat_info is None.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/nonexistent_dfvfs_test_path"
        )
        missing_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, missing_path_spec
        )
        self.assertIsNone(missing_entry.access_time)
        self.assertIsNone(missing_entry.change_time)
        self.assertIsNone(missing_entry.creation_time)
        self.assertIsNone(missing_entry.modification_time)
        self.assertIsNone(missing_entry.size)
        self.assertIsNone(missing_entry._GetDirectory())

        # Path spec with no location (also verifies xattr guard when location=None).
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/"
        )
        test_path_spec.location = None
        test_file_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, test_path_spec
        )
        self.assertEqual(list(test_file_entry.attributes), [])
        self.assertEqual(test_file_entry._GetLink(), "")
        self.assertIsNone(test_file_entry.GetLinkedFileEntry())
        self.assertIsNone(test_file_entry.GetParentFileEntry())

        # _GetLink catches OSError from os.readlink and returns "".
        dangling_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/nonexistent_symlink_target"
        )
        dangling_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, dangling_spec
        )
        dangling_entry.entry_type = definitions.FILE_ENTRY_TYPE_LINK
        self.assertEqual(dangling_entry._GetLink(), "")

        # Root and root-child parent file entry resolution.
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/"
        )
        root_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, root_path_spec
        )
        self.assertIsNone(root_entry.GetParentFileEntry())

        child_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/tmp"
        )
        child_entry = os_file_entry.OSFileEntry(
            self._resolver_context, self._file_system, child_path_spec
        )
        parent_entry = child_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_entry)
        self.assertEqual(parent_entry.path_spec.location, root_path_spec.location)

        # Special POSIX file types via synthetic os.lstat.
        original_os_is_windows = os_file_entry.OSFileEntry._OS_IS_WINDOWS
        os_file_entry.OSFileEntry._OS_IS_WINDOWS = False
        try:
            for mode, expected_type in (
                (stat.S_IFCHR | 0o600, definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE),
                (stat.S_IFBLK | 0o600, definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE),
                (stat.S_IFIFO | 0o600, definitions.FILE_ENTRY_TYPE_PIPE),
                (stat.S_IFSOCK | 0o600, definitions.FILE_ENTRY_TYPE_SOCKET),
            ):
                fake_stat = types.SimpleNamespace(
                    st_mode=mode,
                    st_atime=100,
                    st_ctime=200,
                    st_mtime=300,
                    st_birthtime=50,
                    st_size=0,
                    st_gid=0,
                    st_uid=0,
                    st_ino=1,
                    st_nlink=1,
                )
                original_lstat = os.lstat
                original_islink = os.path.islink
                os.lstat = lambda _path, stat_result=fake_stat: stat_result
                os.path.islink = lambda _path: False
                try:
                    entry = os_file_entry.OSFileEntry(
                        self._resolver_context, self._file_system, child_path_spec
                    )
                finally:
                    os.lstat = original_lstat
                    os.path.islink = original_islink
                self.assertEqual(entry.entry_type, expected_type)
                # Fallback timestamp branches without st_*_ns and with st_birthtime.
                self.assertIsNotNone(entry.access_time)
                self.assertIsNotNone(entry.change_time)
                self.assertIsNotNone(entry.creation_time)
                self.assertIsNotNone(entry.modification_time)
        finally:
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = original_os_is_windows

        # Windows device & timestamp branches.
        def _RaiseNotADevice(_location):
            """Raises OSError to simulate a non-device path."""
            raise OSError("not a device")

        original_os_is_windows = os_file_entry.OSFileEntry._OS_IS_WINDOWS
        original_python_3_11 = os_file_entry.OSFileEntry._PY_3_11_AND_EARLIER
        # pylint: disable=no-member
        original_check_device = pysmdev.check_device
        try:
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = True
            pysmdev.check_device = lambda _location: True
            windows_device = os_file_entry.OSFileEntry(
                self._resolver_context, self._file_system, child_path_spec
            )
            self.assertEqual(
                windows_device.entry_type, definitions.FILE_ENTRY_TYPE_DEVICE
            )
            self.assertIsNone(windows_device.size)

            os_file_entry.OSFileEntry._PY_3_11_AND_EARLIER = True
            pysmdev.check_device = _RaiseNotADevice
            windows_entry = os_file_entry.OSFileEntry(
                self._resolver_context, self._file_system, self._os_path_spec
            )
            self.assertIsNone(windows_entry.change_time)
            self.assertIsNotNone(windows_entry.creation_time)
            windows_entry._stat_info = types.SimpleNamespace(st_ctime=100)
            self.assertIsNotNone(windows_entry.creation_time)

            # Python 3.12+ / macOS / BSD creation_time preserves sub-second
            # precision via st_birthtime_ns or float st_birthtime, handles
            # pre-1970 fractional timestamps, and returns None for non-finite.
            os_file_entry.OSFileEntry._PY_3_11_AND_EARLIER = False
            windows_entry._stat_info = types.SimpleNamespace(
                st_birthtime_ns=1700000000123456789, st_birthtime=1700000000.1234567
            )
            ns_creation = windows_entry.creation_time
            self.assertIsInstance(
                ns_creation, dfdatetime_posix_time.PosixTimeInNanoseconds
            )
            self.assertEqual(ns_creation.timestamp, 1700000000123456789)

            windows_entry._stat_info = types.SimpleNamespace(st_birthtime=-0.5)
            pre1970_creation = windows_entry.creation_time
            self.assertIsInstance(
                pre1970_creation, dfdatetime_posix_time.PosixTimeInNanoseconds
            )
            self.assertEqual(pre1970_creation.timestamp, -500000000)

            windows_entry._stat_info = types.SimpleNamespace(st_birthtime=1700000000.0)
            whole_creation = windows_entry.creation_time
            self.assertIsInstance(whole_creation, dfdatetime_posix_time.PosixTime)
            self.assertEqual(whole_creation.timestamp, 1700000000)

            windows_entry._stat_info = types.SimpleNamespace(st_birthtime=float("nan"))
            self.assertIsNone(windows_entry.creation_time)

            # Windows Volume GUID roots preserve their trailing backslash in
            # _lookup_location.
            for volume_root in (
                "\\\\?\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\",
                "\\\\.\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\",
            ):
                vol_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location="/"
                )
                vol_spec.location = volume_root
                vol_entry = os_file_entry.OSFileEntry(
                    self._resolver_context, self._file_system, vol_spec
                )
                self.assertEqual(vol_entry._lookup_location, volume_root)

            # Subpath under a Windows Volume GUID ending in '}' strips trailing '\'.
            sub_brace_path = (
                "\\\\?\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\dir\\link{1}\\"
            )
            sub_brace_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location="/"
            )
            sub_brace_spec.location = sub_brace_path
            sub_brace_entry = os_file_entry.OSFileEntry(
                self._resolver_context, self._file_system, sub_brace_spec
            )
            self.assertEqual(
                sub_brace_entry._lookup_location, sub_brace_path.rstrip("\\")
            )
        finally:
            os_file_entry.OSFileEntry._OS_IS_WINDOWS = original_os_is_windows
            os_file_entry.OSFileEntry._PY_3_11_AND_EARLIER = original_python_3_11
            pysmdev.check_device = original_check_device

        # _GetAttributes with xattr bytes/str names, trailing-slash stripping,
        # and OSError handling.
        xattr_locations = []

        def _ListExtendedAttributes(location, symlink=False):
            """Records location and returns test xattr names."""
            self.assertTrue(symlink)
            xattr_locations.append(location)
            return [b"user.a", "user.fail"]

        def _GetExtendedAttribute(location, name, symlink=False):
            """Returns a test xattr value or raises OSError."""
            self.assertTrue(symlink)
            xattr_locations.append(location)
            if name == "user.a":
                return b"val"
            raise OSError("denied")

        def _RaiseUnsupported(_location, symlink=False):
            """Raises OSError to simulate unsupported xattr."""
            self.assertTrue(symlink)
            raise OSError("unsupported")

        fake_xattr = types.SimpleNamespace(
            listxattr=_ListExtendedAttributes,
            getxattr=_GetExtendedAttribute,
        )
        fake_xattr_error = types.SimpleNamespace(listxattr=_RaiseUnsupported)

        original_entry_xattr = os_file_entry.xattr
        original_attribute_xattr = os_attribute.xattr
        try:
            os_file_entry.xattr = fake_xattr
            os_attribute.xattr = fake_xattr
            trailing_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location=f"{self._os_path_spec.location:s}{os.path.sep:s}",
            )
            attribute_entry = os_file_entry.OSFileEntry(
                self._resolver_context, self._file_system, trailing_spec
            )
            attributes = attribute_entry._GetAttributes()
            self.assertEqual(len(attributes), 1)
            self.assertEqual(attributes[0].name, "user.a")
            # Trailing separator must be stripped before calling xattr.
            self.assertEqual(
                xattr_locations,
                [
                    self._os_path_spec.location,
                    self._os_path_spec.location,
                    self._os_path_spec.location,
                ],
            )

            os_file_entry.xattr = fake_xattr_error
            attribute_entry = os_file_entry.OSFileEntry(
                self._resolver_context, self._file_system, self._os_path_spec
            )
            self.assertEqual(attribute_entry._GetAttributes(), [])
        finally:
            os_file_entry.xattr = original_entry_xattr
            os_attribute.xattr = original_attribute_xattr


if __name__ == "__main__":
    unittest.main()
