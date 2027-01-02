#!/usr/bin/env python3
"""Tests for the file system implementation using the tarfile."""

import io
import tarfile
import types
import unittest
import zipfile

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import tar_file_system
from dfvfs.vfs import zip_file_system

from tests import test_lib as shared_test_lib


class TARFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the TAR file system."""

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

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/bogus", parent=self._os_path_spec
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=test_os_path_spec
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/folder/syslog",
            parent=test_os_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        # Test on a tar file that has absolute paths.
        test_path = self._GetTestFilePath(["tar", "absolute_paths.tar"])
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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=test_os_path_spec
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/folder/syslog",
            parent=test_os_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        # Test on a tar file that has mixed absolute and relative paths.
        test_path = self._GetTestFilePath(["tar", "mixed_paths.tar"])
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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=test_os_path_spec
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/folder/syslog",
            parent=test_os_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/syslog",
            parent=self._os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/bogus", parent=self._os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=test_os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsVirtual())
        self.assertEqual(file_entry.name, "folder")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/folder/syslog",
            parent=test_os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

        # Test on a tar file that has absolute paths.
        test_path = self._GetTestFilePath(["tar", "absolute_paths.tar"])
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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/folder", parent=test_os_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertTrue(file_entry.IsVirtual())
        self.assertEqual(file_entry.name, "folder")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/folder/syslog",
            parent=test_os_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "syslog")

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testEdgeCasesAndErrors(self):
        """Tests TARFileSystem error handling and GetTARInfoByPathSpec."""
        # Missing parent raises PathSpecError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )
        test_path_spec.parent = None
        with self.assertRaises(errors.PathSpecError):
            tar_file_system.TARFileSystem(self._resolver_context, test_path_spec).Open()

        # Non-TAR file raises OSError (tarfile.ReadError).
        non_tar_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(non_tar_path)
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/",
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=non_tar_path
            ),
        )
        with self.assertRaises(OSError):
            tar_file_system.TARFileSystem(self._resolver_context, test_path_spec).Open()

        file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        file_system.Open()

        # Invalid location returns False in FileEntryExistsByPathSpec.
        self.assertFalse(file_system.FileEntryExistsByPathSpec(types.SimpleNamespace()))

        # GetTARInfoByPathSpec errors and missing member.
        with self.assertRaises(errors.PathSpecError):
            file_system.GetTARInfoByPathSpec(types.SimpleNamespace())
        with self.assertRaises(errors.PathSpecError):
            file_system.GetTARInfoByPathSpec(types.SimpleNamespace(location="relative"))
        self.assertIsNone(
            file_system.GetTARInfoByPathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TAR,
                    location="/missing",
                    parent=self._os_path_spec,
                )
            )
        )

    def testArchivePathTraversalAndNormalization(self):
        """Tests that traversal archive members are rejected and '.' is normalized."""
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w") as archive:
            for member_name, payload in (
                ("../../etc/passwd", b"escape"),
                ("./dir/./file.txt", b"hello"),
                ("dir/../other.txt", b"world"),
            ):
                info = tarfile.TarInfo(name=member_name)
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))

        resolver_context = context.Context()
        tar_parent = fake_path_spec.FakePathSpec(location="/traversal.tar")
        tar_file_obj = fake_file_io.FakeFile(
            resolver_context, tar_parent, tar_buffer.getvalue()
        )
        tar_file_obj.Open()
        resolver_context.CacheFileObject(tar_parent, tar_file_obj)

        tar_root = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=tar_parent
        )
        tar_fs = tar_file_system.TARFileSystem(resolver_context, tar_root)
        tar_fs.Open()
        try:
            self.assertFalse(
                tar_fs.FileEntryExistsByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_TAR,
                        location="/../../etc/passwd",
                        parent=tar_parent,
                    )
                )
            )
            self.assertTrue(
                tar_fs.FileEntryExistsByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_TAR,
                        location="/dir/file.txt",
                        parent=tar_parent,
                    )
                )
            )
            self.assertTrue(
                tar_fs.FileEntryExistsByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_TAR,
                        location="/other.txt",
                        parent=tar_parent,
                    )
                )
            )
            self.assertEqual(
                sorted(tar_fs.GetDirectoryEntries("/")), ["/dir", "/other.txt"]
            )
        finally:
            tar_file_obj.close()

        # Verify ZIP traversal rejection and file+dir collision handling in both
        # forward and reverse member orders.
        for reverse_order in (False, True):
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w") as archive:
                archive.writestr("../../outside.txt", b"bad")
                archive.writestr("./safe/ok.txt", b"good")
                if reverse_order:
                    archive.writestr("both/nested.txt", b"nested-data")
                    archive.writestr("both", b"file-data")
                else:
                    archive.writestr("both", b"file-data")
                    archive.writestr("both/nested.txt", b"nested-data")

            zip_parent = fake_path_spec.FakePathSpec(
                location=f"/traversal_{reverse_order!s}.zip"
            )
            zip_file_obj = fake_file_io.FakeFile(
                resolver_context, zip_parent, zip_buffer.getvalue()
            )
            zip_file_obj.Open()
            resolver_context.CacheFileObject(zip_parent, zip_file_obj)

            zip_root = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_ZIP, location="/", parent=zip_parent
            )
            zip_fs = zip_file_system.ZipFileSystem(resolver_context, zip_root)
            zip_fs.Open()
            try:
                self.assertEqual(
                    sorted(zip_fs.GetDirectoryEntries("/")),
                    ["/both", "/both/", "/safe/"],
                )
                # Walking from root visits both the file '/both' and the nested
                # subtree '/both/nested.txt'.
                root_children = list(zip_fs.GetRootFileEntry().sub_file_entries)
                nested_names = []
                for child in root_children:
                    if child.IsDirectory():
                        nested_names.extend(sub.name for sub in child.sub_file_entries)
                self.assertIn("nested.txt", nested_names)
                file_entry = zip_fs.GetFileEntryByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_ZIP,
                        location="/both",
                        parent=zip_parent,
                    )
                )
                self.assertIsNotNone(file_entry)
                self.assertTrue(file_entry.IsFile())

                directory_entry = zip_fs.GetFileEntryByPathSpec(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_ZIP,
                        location="/both/",
                        parent=zip_parent,
                    )
                )
                self.assertIsNotNone(directory_entry)
                self.assertTrue(directory_entry.IsDirectory())
                self.assertEqual(
                    [entry.name for entry in directory_entry.sub_file_entries],
                    ["nested.txt"],
                )
                self.assertTrue(
                    zip_fs.FileEntryExistsByPathSpec(
                        path_spec_factory.Factory.NewPathSpec(
                            definitions.TYPE_INDICATOR_ZIP,
                            location="/safe/ok.txt",
                            parent=zip_parent,
                        )
                    )
                )
            finally:
                zip_file_obj.close()

        # Corrupt second TAR member (truncated GNU longname) raises OSError
        # during getmembers() and does not leave _tar_file assigned.
        try:
            bad_tar_buffer = io.BytesIO()
            with tarfile.open(fileobj=bad_tar_buffer, mode="w") as archive:
                info = tarfile.TarInfo("first.txt")
                info.size = 4
                archive.addfile(info, io.BytesIO(b"abcd"))
            longname_info = tarfile.TarInfo("././@LongLink")
            longname_info.type = tarfile.GNUTYPE_LONGNAME
            longname_info.size = 100
            corrupt_bytes = (
                bad_tar_buffer.getvalue()[:1024] + longname_info.tobuf() + b"short"
            )
            bad_tar_parent = fake_path_spec.FakePathSpec(location="/corrupt.tar")
            bad_tar_obj = fake_file_io.FakeFile(
                resolver_context, bad_tar_parent, corrupt_bytes
            )
            bad_tar_obj.Open()
            resolver_context.CacheFileObject(bad_tar_parent, bad_tar_obj)
            bad_tar_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR, location="/", parent=bad_tar_parent
            )
            bad_tar_fs = tar_file_system.TARFileSystem(resolver_context, bad_tar_spec)
            with self.assertRaises(OSError):
                bad_tar_fs.Open()
            self.assertIsNone(bad_tar_fs._tar_file)
            bad_tar_obj.close()

            # Non-string locations return False/None or PathSpecError safely.
            good_tar_fs = tar_file_system.TARFileSystem(
                resolver_context, self._tar_path_spec
            )
            good_tar_fs.Open()
            for bad_location in (b"/syslog", 123):
                bad_loc_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TAR,
                    location=bad_location,
                    parent=self._os_path_spec,
                )
                self.assertFalse(good_tar_fs.FileEntryExistsByPathSpec(bad_loc_spec))
                self.assertIsNone(good_tar_fs.GetFileEntryByPathSpec(bad_loc_spec))
                self.assertIsNone(
                    good_tar_fs.GetSubFileEntryByName(bad_loc_spec, "syslog")
                )
                with self.assertRaises(errors.PathSpecError):
                    good_tar_fs.GetTARInfoByPathSpec(bad_loc_spec)
        finally:
            resolver_context.Empty()

    def testLookupsUseArchiveIndex(self):
        """Tests that lookups and listings do not scan the archive members."""
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w") as archive:
            # Note that a/sub/, virtual/ and virtual/deep/ are not defined.
            for member_name, member_type in (
                ("a/", tarfile.DIRTYPE),
                ("a/b.txt", tarfile.REGTYPE),
                ("a/sub/c.txt", tarfile.REGTYPE),
                ("e.txt", tarfile.REGTYPE),
                ("virtual/deep/f.txt", tarfile.REGTYPE),
            ):
                tar_info = tarfile.TarInfo(name=member_name)
                tar_info.type = member_type
                archive.addfile(tar_info)

        tar_parent = fake_path_spec.FakePathSpec(location="/index.tar")
        tar_file_object = fake_file_io.FakeFile(
            self._resolver_context, tar_parent, tar_buffer.getvalue()
        )
        tar_file_object.Open()
        self._resolver_context.CacheFileObject(tar_parent, tar_file_object)

        tar_root = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=tar_parent
        )
        file_system = tar_file_system.TARFileSystem(self._resolver_context, tar_root)
        file_system.Open()

        def _RaiseOnScan(*_args, **_kwargs):
            raise AssertionError("Unexpected scan of the archive members.")

        tar_file = file_system.GetTARFile()
        tar_file.getmember = _RaiseOnScan
        tar_file.getmembers = _RaiseOnScan
        tar_file.getnames = _RaiseOnScan

        for location, expected_locations in (
            ("/", ["/a", "/e.txt", "/virtual"]),
            ("/a", ["/a/b.txt", "/a/sub"]),
            ("/a/", ["/a/b.txt", "/a/sub"]),
            ("/virtual", ["/virtual/deep"]),
            ("/virtual/deep/", ["/virtual/deep/f.txt"]),
            ("/none", []),
        ):
            with self.subTest(location=location):
                self.assertEqual(
                    file_system.GetDirectoryEntries(location), expected_locations
                )

        for location, member_name, is_directory in (
            ("/a", "a", True),
            ("/a/", "a", True),
            ("/a/b.txt", "a/b.txt", False),
            ("/virtual", None, True),
            ("/virtual/deep", None, True),
            ("/virtual/deep/", None, True),
            ("/virtual/deep/f.txt", "virtual/deep/f.txt", False),
        ):
            with self.subTest(location=location):
                path_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TAR, location=location, parent=tar_parent
                )
                self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

                tar_info = file_system.GetTARInfoByPathSpec(path_spec)
                self.assertEqual(getattr(tar_info, "name", None), member_name)

                file_entry = file_system.GetFileEntryByPathSpec(path_spec)
                self.assertIsNotNone(file_entry)
                self.assertEqual(file_entry.IsDirectory(), is_directory)
                self.assertEqual(file_entry.IsVirtual(), member_name is None)

        for location in ("/none", "/none/", "/a/none"):
            with self.subTest(location=location):
                path_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TAR, location=location, parent=tar_parent
                )
                self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))
                self.assertIsNone(file_system.GetTARInfoByPathSpec(path_spec))
                self.assertIsNone(file_system.GetFileEntryByPathSpec(path_spec))

        for location, expected_sub_file_entries in (
            ("/", [("a", False), ("e.txt", False), ("virtual", True)]),
            ("/a", [("b.txt", False), ("sub", True)]),
            ("/virtual", [("deep", True)]),
        ):
            with self.subTest(location=location):
                path_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_TAR, location=location, parent=tar_parent
                )
                file_entry = file_system.GetFileEntryByPathSpec(path_spec)
                sub_file_entries = [
                    (sub_file_entry.name, sub_file_entry.IsVirtual())
                    for sub_file_entry in file_entry.sub_file_entries
                ]
                self.assertEqual(sub_file_entries, expected_sub_file_entries)

                for name, is_virtual in expected_sub_file_entries:
                    sub_file_entry = file_entry.GetSubFileEntryByName(name)
                    self.assertIsNotNone(sub_file_entry)
                    self.assertEqual(sub_file_entry.name, name)
                    self.assertEqual(sub_file_entry.IsVirtual(), is_virtual)

                self.assertIsNone(file_entry.GetSubFileEntryByName("none"))


if __name__ == "__main__":
    unittest.main()
