#!/usr/bin/env python3
"""Tests for the operating system file system implementation."""

import os
import platform
import types
import unittest

import pysmdev

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import os_file_system

from tests import test_lib as shared_test_lib


def TestPlatformSystem():
    """Test function to emulate platform.system() == 'Windows'."""
    return "Windows"


def TestPlatformSystemLinux():
    """Test function to emulate platform.system() == 'Linux'."""
    return "Linux"


class OSFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the operating system file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Test the __init__ function."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )

        self.assertIsNotNone(file_system)

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )

        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        test_path = self._GetTestFilePath(["testdir_os", "file6.txt"])
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )

        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "file1.txt")

        test_path = self._GetTestFilePath(["testdir_os", "file6.txt"])
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )

        if platform.system() == "Windows":
            # Return the root with the drive letter of the volume the current
            # working directory is on.
            expected_location = os.getcwd()
            expected_location, _, _ = expected_location.partition("\\")
        else:
            expected_location = ""

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, expected_location)

    def testJoinPathWindows(self):
        """Test the join path functionality for Windows."""
        # In this test we emulate we are running on Windows.
        original_platform_system = platform.system
        platform.system = TestPlatformSystem

        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )
        setattr(file_system, "PATH_SEPARATOR", "\\")

        expected_path = "\\\\.\\PhysicalDrive0"

        path = file_system.JoinPath(["\\\\.\\PhysicalDrive0"])
        self.assertEqual(path, expected_path)

        expected_path = "\\\\.\\C:"

        path = file_system.JoinPath(["\\\\.\\C:"])
        self.assertEqual(path, expected_path)

        expected_path = "C:"

        path = file_system.JoinPath(["\\\\.\\C:\\"])
        self.assertEqual(path, expected_path)

        expected_path = "\\\\?\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\test1"

        path = file_system.JoinPath(
            ["\\\\?\\Volume{26a21bda-a627-11d7-9931-806e6f6e6963}\\", "test1"]
        )
        self.assertEqual(path, expected_path)

        expected_path = "C:\\test1\\test2\\test3"

        path = file_system.JoinPath(["C:", "test1", "test2", "test3"])
        self.assertEqual(path, expected_path)

        path = file_system.JoinPath(["C:\\", "test1\\\\", "\\\\test2", "test3\\"])
        self.assertEqual(path, expected_path)

        path = file_system.JoinPath(["C:\\test1\\\\", "\\\\test2\\test3"])
        self.assertEqual(path, expected_path)

        path = file_system.JoinPath(["\\\\.\\C:\\", "test1", "test2", "test3"])
        self.assertEqual(path, expected_path)

        path = file_system.JoinPath(["\\\\.\\C:\\test1", "test2", "test3"])
        self.assertEqual(path, expected_path)

        path = file_system.JoinPath(["\\\\.\\C:\\test1\\test2", "test3"])
        self.assertEqual(path, expected_path)

        expected_path = "\\\\server\\share\\directory\\file.txt"

        path = file_system.JoinPath(["\\\\server\\share", "directory", "file.txt"])
        self.assertEqual(path, expected_path)

        # Standalone Windows device, extended-length, and UNC prefixes do not
        # double the separator when joined with subsequent segments.
        self.assertEqual(
            file_system.JoinPath(["\\\\?\\", "C:", "Windows"]),
            "\\\\?\\C:\\Windows",
        )
        self.assertEqual(
            file_system.JoinPath(["\\\\.\\", "PhysicalDrive0"]),
            "\\\\.\\PhysicalDrive0",
        )
        self.assertEqual(
            file_system.JoinPath(["\\\\", "server", "share"]),
            "\\\\server\\share",
        )
        self.assertEqual(
            file_system.JoinPath(["\\\\?\\\\C:\\dir", "file.txt"]),
            "\\\\?\\C:\\dir\\file.txt",
        )

        platform.system = original_platform_system

    def testJoinPathWithSpecialPathSegments(self):
        """Test the join path functionality with special path segments."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )
        setattr(file_system, "PATH_SEPARATOR", "/")

        original_platform_system = platform.system
        platform.system = TestPlatformSystemLinux

        try:
            path = file_system.JoinPath([None, "test1", None, "test2", None])
            self.assertEqual(path, "/test1/test2")

            path = file_system.JoinPath(["", "test1", "", "test2", ""])
            self.assertEqual(path, "/test1/test2")

            path = file_system.JoinPath([None])
            self.assertEqual(path, "/")

            path = file_system.JoinPath([])
            self.assertEqual(path, "/")

            path = file_system.JoinPath([".", "test1", "..", "test2"])
            self.assertEqual(path, "/./test1/../test2")

        finally:
            platform.system = original_platform_system

    def testJoinPathWithSpecialPathSegmentsWindows(self):
        """Test the join path functionality with special path segments on Windows."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        file_system = os_file_system.OSFileSystem(
            self._resolver_context, test_os_path_spec
        )
        setattr(file_system, "PATH_SEPARATOR", "\\")

        # In this test we emulate we are running on Windows.
        original_platform_system = platform.system
        platform.system = TestPlatformSystem

        try:
            path = file_system.JoinPath([None, "C:", None, "test1", None])
            self.assertEqual(path, "C:\\test1")

            path = file_system.JoinPath(["", "C:", "", "test1", ""])
            self.assertEqual(path, "C:\\test1")

            path = file_system.JoinPath([None])
            self.assertEqual(path, "\\")

            path = file_system.JoinPath(["C:", ".", "test1", ".."])
            self.assertEqual(path, "C:\\.\\test1\\..")

            path_segments = ["C:\\test1", "test2"]
            path = file_system.JoinPath(path_segments)
            self.assertEqual(path, "C:\\test1\\test2")
            self.assertEqual(path_segments, ["C:\\test1", "test2"])

        finally:
            platform.system = original_platform_system

    def testEdgeCasesAndWindowsBranches(self):
        """Tests OSFileSystem error handling and simulated Windows branches."""
        # _Open with parent raises PathSpecError.
        test_path = self._GetTestFilePath(["testdir_os"])
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        os_path_spec.parent = os_path_spec
        with self.assertRaises(errors.PathSpecError):
            os_file_system.OSFileSystem(self._resolver_context, os_path_spec).Open()

        file_system = os_file_system.OSFileSystem(
            self._resolver_context,
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=test_path
            ),
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(types.SimpleNamespace()))

        # Embedded NUL bytes in location return False/None instead of ValueError.
        nul_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/tmp/a\x00b"
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(nul_spec))
        self.assertIsNone(file_system.GetFileEntryByPathSpec(nul_spec))

        # Mounted OSPathSpec with embedded NUL also returns False/None.
        self._resolver_context.RegisterMountPoint(
            "NUL_MNT",
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=test_path
            ),
        )
        try:
            mounted_nul_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location="/foo\x00bar",
                parent=path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_MOUNT, identifier="NUL_MNT"
                ),
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(mounted_nul_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(mounted_nul_spec))
        finally:
            self._resolver_context.DeregisterMountPoint("NUL_MNT")

        # Windows device check, access denied, GetRootFileEntry, and JoinPath.
        def _RaiseAccessDenied(_location):
            """Raises OSError with ' access denied '."""
            raise OSError("error: access denied to device")

        original_system = platform.system
        original_check_device = pysmdev.check_device
        original_exists = os.path.exists
        original_getcwd = os.getcwd
        try:
            platform.system = lambda: "Windows"
            pysmdev.check_device = _RaiseAccessDenied
            self.assertTrue(
                file_system.FileEntryExistsByPathSpec(
                    types.SimpleNamespace(location="\\\\.\\C:")
                )
            )

            # GetRootFileEntry on Windows when os.path.exists is False -> None.
            os.getcwd = lambda: "C:\\Users\\test"
            os.path.exists = lambda _path: False
            self.assertIsNone(file_system.GetRootFileEntry())

            # JoinPath on Windows does not mutate caller's list and accepts tuples.
            setattr(file_system, "PATH_SEPARATOR", "\\")
            self.assertEqual(
                file_system.JoinPath(["dir", "file.txt"]), "\\dir\\file.txt"
            )
            segments = ["C:\\", "dir", "file.txt"]
            self.assertEqual(file_system.JoinPath(segments), "C:\\dir\\file.txt")
            self.assertEqual(segments, ["C:\\", "dir", "file.txt"])
            self.assertEqual(file_system.JoinPath(("C:\\", "dir")), "C:\\dir")
        finally:
            platform.system = original_system
            pysmdev.check_device = original_check_device
            os.path.exists = original_exists
            os.getcwd = original_getcwd


if __name__ == "__main__":
    unittest.main()
