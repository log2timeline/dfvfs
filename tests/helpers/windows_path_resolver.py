#!/usr/bin/env python3
"""Tests for the Windows path resolver object."""

import types
import unittest

from dfvfs.helpers import fake_file_system_builder
from dfvfs.helpers import windows_path_resolver
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.path import os_path_spec
from dfvfs.path import raw_path_spec
from dfvfs.path import tsk_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_entry
from dfvfs.vfs import os_file_system
from dfvfs.vfs import tsk_file_system

from tests import test_lib as shared_test_lib


class WindowsPathResolverTest(shared_test_lib.BaseTestCase):
    """The unit test for the windows path resolver object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

        test_file = self._GetTestFilePath([])
        self._SkipIfPathNotExists(test_file)

        self._os_path_spec = os_path_spec.OSPathSpec(location=test_file)
        self._os_file_system = os_file_system.OSFileSystem(
            self._resolver_context, self._os_path_spec
        )

        # TODO: add RAW volume only test image.

        test_file = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        self._raw_path_spec = raw_path_spec.RawPathSpec(parent=path_spec)
        self._tsk_path_spec = tsk_path_spec.TSKPathSpec(
            location="/", parent=self._raw_path_spec
        )

        self._tsk_file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._tsk_file_system.Open()

    def testResolvePathDirectory(self):
        """Test the resolve path function on a mount point directory."""
        path_resolver = windows_path_resolver.WindowsPathResolver(
            self._os_file_system, self._os_path_spec
        )

        expected_path = self._GetTestFilePath(["testdir_os", "file1.txt"])

        windows_path = "C:\\testdir_os\\file1.txt"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        test_windows_path = path_resolver.GetWindowsPath(path_spec)
        self.assertEqual(test_windows_path, windows_path)

        windows_path = "C:\\testdir_os\\file6.txt"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

    def testResolvePathImage(self):
        """Test the resolve path function on a storage media image."""
        path_resolver = windows_path_resolver.WindowsPathResolver(
            self._tsk_file_system, self._raw_path_spec
        )
        expected_path = (
            "/System Volume Information/{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        windows_path = (
            "C:\\System Volume Information\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        test_windows_path = path_resolver.GetWindowsPath(path_spec)
        self.assertEqual(test_windows_path, windows_path)

        windows_path = (
            "\\\\?\\C:\\System Volume Information"
            "\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        windows_path = (
            "\\\\.\\C:\\System Volume Information"
            "\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        expected_path = "/passwords.txt"

        windows_path = "\\PASSWORDS.TXT"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        windows_path = "C:\\..\\PASSWORDS.TXT"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        expected_path = "/"

        windows_path = "\\"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        windows_path = "S"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "\\\\?\\"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "\\\\.\\"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "\\\\?\\UNC\\server\\share\\directory\\file.txt"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "\\\\server\\share\\directory\\file.txt"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "SYSLOG.GZ"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = ".\\SYSLOG.GZ"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        windows_path = "..\\SYSLOG.GZ"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

    def testResolvePathWithEnvironmentVariable(self):
        """Test the resolve path function with environment variable expansion."""
        path_resolver = windows_path_resolver.WindowsPathResolver(
            self._tsk_file_system, self._raw_path_spec
        )
        path_resolver.SetEnvironmentVariable(
            "SystemRoot", "C:\\System Volume Information"
        )
        expected_path = (
            "/System Volume Information/{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        windows_path = "%SystemRoot%\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

        expected_windows_path = (
            "C:\\System Volume Information\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        )
        test_windows_path = path_resolver.GetWindowsPath(path_spec)
        self.assertEqual(test_windows_path, expected_windows_path)

        windows_path = "%WinDir%\\{3808876b-c176-4e48-b7ae-04046e6cc752}"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNone(path_spec)

        # Test resolving multi path segment environment variables.
        path_resolver = windows_path_resolver.WindowsPathResolver(
            self._os_file_system, self._os_path_spec
        )
        expected_path = self._GetTestFilePath(["testdir_os", "subdir1", "file6.txt"])

        path_resolver.SetEnvironmentVariable("Test", "C:\\testdir_os\\subdir1")

        windows_path = "%Test%\\file6.txt"
        path_spec = path_resolver.ResolvePath(windows_path)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, expected_path)

    def testResolvePathDirectoryCache(self):
        """Test the resolve path function caches directory listings."""
        file_system_builder = fake_file_system_builder.FakeFileSystemBuilder()
        for location in (
            "/Windows/System32/Config/SAM",
            "/Windows/System32/Config/SYSTEM",
            "/Windows/System32/drivers/etc/hosts",
            "/Windows/system32/lower.txt",
            "/WINDOWS/Other.txt",
            "/Users/Test/NTUSER.DAT",
        ):
            file_system_builder.AddFile(location, b"data")

        file_system = file_system_builder.file_system
        mount_point = fake_path_spec.FakePathSpec(location="/")

        windows_paths = [
            "C:\\Windows\\System32\\Config\\SAM",
            "C:\\windows\\SYSTEM32\\config\\sam",
            "C:\\Windows\\system32\\lower.txt",
            "C:\\WINDOWS\\SYSTEM32\\LOWER.TXT",
            "C:\\Windows\\Other.txt",
            "C:\\windows\\other.txt",
            "C:\\WINDOWS\\Other.txt",
            "C:\\Windows\\System32\\Config\\Missing",
            "C:\\Windows\\System32\\..\\System32\\drivers\\ETC\\hosts",
            "C:\\Windows\\.\\System32\\\\Config",
            "C:\\users\\TEST\\ntuser.dat",
            "C:\\Missing\\File",
        ]

        path_resolver = windows_path_resolver.WindowsPathResolver(
            file_system, mount_point
        )
        # The fake file system is a system level file system, for which the
        # cache is disabled by default, but the content is static in this test.
        path_resolver._use_directory_cache = True

        # The reference resolver does not cache and uses the file entry
        # GetSubFileEntryByName function directly.
        reference_resolver = windows_path_resolver.WindowsPathResolver(
            file_system, mount_point
        )
        reference_resolver._use_directory_cache = False

        expected_locations = {}
        for windows_path in windows_paths:
            path_spec = reference_resolver.ResolvePath(windows_path)
            expected_locations[windows_path] = path_spec.location if path_spec else None

        listing_counts = {}
        original_property = fake_file_entry.FakeFileEntry.sub_file_entries

        def _CountingSubFileEntries(file_entry):
            """Counts the listings per directory."""
            location = file_entry.path_spec.location
            listing_counts[location] = listing_counts.get(location, 0) + 1
            return original_property.fget(file_entry)

        fake_file_entry.FakeFileEntry.sub_file_entries = property(
            _CountingSubFileEntries
        )
        try:
            for _ in range(3):
                for windows_path in windows_paths:
                    path_spec = path_resolver.ResolvePath(windows_path)
                    location = path_spec.location if path_spec else None
                    self.assertEqual(
                        location, expected_locations[windows_path], msg=windows_path
                    )
        finally:
            fake_file_entry.FakeFileEntry.sub_file_entries = original_property

        # Each directory is listed once, where without the cache every resolved
        # path segment lists its directory again.
        self.assertIsNotNone(listing_counts)
        for location, count in listing_counts.items():
            self.assertEqual(count, 1, msg=location)

    def testEdgeCasesAndErrors(self):
        """Tests validation errors, cache eviction, and path edge cases."""
        with self.assertRaises(ValueError):
            windows_path_resolver.WindowsPathResolver(None, self._os_path_spec)

        with self.assertRaises(errors.PathSpecError):
            windows_path_resolver.WindowsPathResolver(
                self._os_file_system, types.SimpleNamespace()
            )

        path_resolver = windows_path_resolver.WindowsPathResolver(
            self._os_file_system, self._os_path_spec
        )
        # Volume-relative path (C:file.txt without backslash) returns None.
        self.assertIsNone(path_resolver.ResolvePath("C:file.txt"))
        # Malformed environment variable prefix returns None.
        self.assertIsNone(path_resolver.ResolvePath("%unclosed\\file.txt"))

        # _ResolvePath when GetFileEntryByPathSpec returns None.
        missing_mount = os_path_spec.OSPathSpec(location="/no/such/mount/point")
        missing_resolver = windows_path_resolver.WindowsPathResolver(
            self._os_file_system, missing_mount
        )
        self.assertIsNone(missing_resolver.ResolvePath("C:\\file.txt"))

        # GetWindowsPath error conditions.
        with self.assertRaises(errors.PathSpecError):
            path_resolver.GetWindowsPath(types.SimpleNamespace())

        with self.assertRaises(errors.PathSpecError):
            path_resolver.GetWindowsPath(os_path_spec.OSPathSpec(location="/other"))

        with self.assertRaises(errors.PathSpecError):
            path_resolver.GetWindowsPath(
                fake_path_spec.FakePathSpec(
                    location=f"{self._os_path_spec.location:s}/file.txt"
                )
            )

        tsk_resolver = windows_path_resolver.WindowsPathResolver(
            self._tsk_file_system, self._raw_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            tsk_resolver.GetWindowsPath(types.SimpleNamespace(location="/a"))

        with self.assertRaises(errors.PathSpecError):
            tsk_resolver.GetWindowsPath(
                tsk_path_spec.TSKPathSpec(location="/a", parent=missing_mount)
            )

        # Directory cache eviction when exceeding _MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES.
        builder = fake_file_system_builder.FakeFileSystemBuilder()
        builder.AddFile("/d1/a.txt", b"a")
        builder.AddFile("/d2/b.txt", b"b")
        cache_resolver = windows_path_resolver.WindowsPathResolver(
            builder.file_system, fake_path_spec.FakePathSpec(location="/")
        )
        cache_resolver._use_directory_cache = True
        setattr(cache_resolver, "_MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES", 1)
        self.assertIsNotNone(cache_resolver.ResolvePath("C:\\d1\\a.txt"))
        self.assertIsNotNone(cache_resolver.ResolvePath("C:\\d2\\b.txt"))
        self.assertEqual(len(cache_resolver._directory_cache), 1)

        # ".." must pop the last segment, not the first, and cyclic environment
        # variables must terminate cleanly instead of looping forever.
        builder.AddFile("/Windows/drivers/etc/hosts", b"127.0.0.1")
        builder.AddFile("/Windows/System32/cmd.exe", b"mz")
        dotdot_resolver = windows_path_resolver.WindowsPathResolver(
            builder.file_system, fake_path_spec.FakePathSpec(location="/")
        )
        resolved = dotdot_resolver.ResolvePath(
            "C:\\Windows\\System32\\..\\drivers\\etc\\hosts"
        )
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.location, "/Windows/drivers/etc/hosts")

        dotdot_resolver.SetEnvironmentVariable("LOOP", "\\Windows\\..\\%LOOP%")
        self.assertIsNone(dotdot_resolver.ResolvePath("%LOOP%\\hosts"))

        # Single sibling raising BackEndError on .name does not abort resolution.
        class _BadNameEntry:
            """Synthetic file entry whose name raises BackEndError."""

            @property
            def name(self):
                """Raises BackEndError."""
                raise errors.BackEndError("non UTF-8 name")

        good_child = types.SimpleNamespace(
            name="target.txt",
            path_spec=fake_path_spec.FakePathSpec(location="/target.txt"),
            sub_file_entries=[],
        )
        root_with_bad_sibling = types.SimpleNamespace(
            name="",
            path_spec=fake_path_spec.FakePathSpec(location="/"),
            sub_file_entries=[_BadNameEntry(), good_child],
        )
        bad_sibling_fs = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_TSK,
            GetRootFileEntry=lambda: root_with_bad_sibling,
            JoinPath=lambda segments: "/" + "/".join(segments),
        )
        bad_sibling_resolver = windows_path_resolver.WindowsPathResolver(
            bad_sibling_fs, fake_path_spec.FakePathSpec(location="/disk.raw")
        )
        bad_sibling_resolver._use_directory_cache = True
        resolved_good = bad_sibling_resolver.ResolvePath("C:\\TARGET.TXT")
        self.assertIsNotNone(resolved_good)
        self.assertEqual(resolved_good.location, "/target.txt")

        # Chained environment variables starting with %VAR% are preserved, and
        # standard drive-only (C:) / plain relative (Alice) values work.
        builder.AddFile("/Users/Test/Temp/note.txt", b"ok")
        builder.AddFile("/Users/Alice/NTUSER.DAT", b"regf")
        dotdot_resolver.SetEnvironmentVariable("UserProfile", "C:\\Users\\Test")
        dotdot_resolver.SetEnvironmentVariable("TEMP", "%UserProfile%\\Temp")
        chained_resolved = dotdot_resolver.ResolvePath("%TEMP%\\note.txt")
        self.assertIsNotNone(chained_resolved)
        self.assertEqual(chained_resolved.location, "/Users/Test/Temp/note.txt")

        dotdot_resolver.SetEnvironmentVariable("SystemDrive", "C:")
        dotdot_resolver.SetEnvironmentVariable("USERNAME", "Alice")
        env_resolved = dotdot_resolver.ResolvePath(
            "%SystemDrive%\\Users\\%USERNAME%\\NTUSER.DAT"
        )
        self.assertIsNotNone(env_resolved)
        self.assertEqual(env_resolved.location, "/Users/Alice/NTUSER.DAT")

        # Sibling directory with shared string prefix is rejected as outside mount.
        sibling_path_spec = os_path_spec.OSPathSpec(
            location=f"{self._os_path_spec.location:s}_sibling/file.txt"
        )
        with self.assertRaises(errors.PathSpecError):
            path_resolver.GetWindowsPath(sibling_path_spec)

        # Oversized directory (> _MAXIMUM_CACHED_DIRECTORY_ENTRIES) keeps first
        # exact match, falls back to case-insensitive match, and marks directory
        # uncacheable to avoid repeated full scans.
        direct_lookup_calls = []

        class _LargeSyntheticDirectory:
            """Synthetic directory with more entries than the cache threshold."""

            def __init__(self, location, entries):
                """Initializes synthetic directory."""
                self.path_spec = fake_path_spec.FakePathSpec(location=location)
                self.sub_file_entries = entries

            def GetSubFileEntryByName(self, name, case_sensitive=True):
                """Records direct lookup calls."""
                direct_lookup_calls.append((name, case_sensitive))
                for entry in self.sub_file_entries:
                    if entry.name == name:
                        return entry
                return None

        large_entries = [
            types.SimpleNamespace(name=None, tag=0),
            types.SimpleNamespace(name="target.txt", tag=1),
            types.SimpleNamespace(name="Target.txt", tag=2),
            types.SimpleNamespace(name="Target.txt", tag=3),
            types.SimpleNamespace(name="other.txt", tag=4),
        ]
        large_resolver = windows_path_resolver.WindowsPathResolver(
            builder.file_system, fake_path_spec.FakePathSpec(location="/")
        )
        large_resolver._use_directory_cache = True
        setattr(large_resolver, "_MAXIMUM_CACHED_DIRECTORY_ENTRIES", 2)

        exact_dir = _LargeSyntheticDirectory("/large_exact", large_entries)
        found = large_resolver._GetSubFileEntryByName(exact_dir, "Target.txt")
        self.assertEqual(found.tag, 2)
        self.assertIs(
            large_resolver._directory_cache.get(exact_dir.path_spec.comparable),
            windows_path_resolver.WindowsPathResolver._UNCACHEABLE_DIRECTORY,
        )

        # Subsequent lookup delegates directly without rebuilding cache dicts.
        found_again = large_resolver._GetSubFileEntryByName(exact_dir, "Target.txt")
        self.assertEqual(found_again.tag, 2)
        self.assertEqual(direct_lookup_calls, [("Target.txt", False)])

        # Case-insensitive fallback when no exact match exists in large dir.
        ci_dir = _LargeSyntheticDirectory("/large_ci", large_entries)
        ci_found = large_resolver._GetSubFileEntryByName(ci_dir, "TARGET.TXT")
        self.assertEqual(ci_found.tag, 1)

        # When an exact match was already found before the cache cap is hit,
        # iteration stops immediately at entry cap + 1 instead of scanning tail.
        yielded_count = [0]

        def _CountingEntries():
            """Yields an early exact match followed by a long tail."""
            entries = [
                types.SimpleNamespace(name="early.txt", tag=10),
                types.SimpleNamespace(name="other1.txt", tag=11),
                types.SimpleNamespace(name="other2.txt", tag=12),
                types.SimpleNamespace(name="other3.txt", tag=13),
                types.SimpleNamespace(name="other4.txt", tag=14),
            ]
            for entry in entries:
                yielded_count[0] += 1
                yield entry

        early_dir = _LargeSyntheticDirectory("/large_early", _CountingEntries())
        early_found = large_resolver._GetSubFileEntryByName(early_dir, "early.txt")
        self.assertEqual(early_found.tag, 10)
        self.assertEqual(yielded_count[0], 3)

        # Mounted OSFileSystem preserves MountPathSpec parent in ResolvePath
        # and enforces it in GetWindowsPath.
        self._resolver_context.RegisterMountPoint("WIN_MNT", self._os_path_spec)
        try:
            mount_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="WIN_MNT"
            )
            mounted_root = os_path_spec.OSPathSpec(
                location=self._os_file_system.PATH_SEPARATOR, parent=mount_spec
            )
            mounted_resolver = windows_path_resolver.WindowsPathResolver(
                self._os_file_system, mounted_root
            )
            resolved_mounted = mounted_resolver.ResolvePath("C:\\testdir_os\\file1.txt")
            self.assertIsNotNone(resolved_mounted)
            self.assertEqual(resolved_mounted.parent, mount_spec)
            self.assertEqual(
                mounted_resolver.GetWindowsPath(resolved_mounted),
                "C:\\testdir_os\\file1.txt",
            )
            with self.assertRaises(errors.PathSpecError):
                mounted_resolver.GetWindowsPath(
                    os_path_spec.OSPathSpec(location="/testdir_os/file1.txt")
                )

            # Reverse case: unmounted root rejects a mounted OSPathSpec.
            unmounted_root_resolver = windows_path_resolver.WindowsPathResolver(
                self._os_file_system,
                os_path_spec.OSPathSpec(location=self._os_file_system.PATH_SEPARATOR),
            )
            with self.assertRaises(errors.PathSpecError):
                unmounted_root_resolver.GetWindowsPath(resolved_mounted)

            # Mounted OSPathSpec with '..' traversal outside mount is rejected.
            sep = self._os_file_system.PATH_SEPARATOR
            sub_mount = os_path_spec.OSPathSpec(
                location=f"{sep:s}sub", parent=mount_spec
            )
            sub_mounted_resolver = windows_path_resolver.WindowsPathResolver(
                self._os_file_system, sub_mount
            )
            with self.assertRaises(errors.PathSpecError):
                sub_mounted_resolver.GetWindowsPath(
                    os_path_spec.OSPathSpec(
                        location=f"{sep:s}sub{sep:s}..{sep:s}secret.txt",
                        parent=mount_spec,
                    )
                )

            # Non-system-level GetWindowsPath rejects mismatched type_indicator.
            raw_mount = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW, parent=self._os_path_spec
            )
            ntfs_like_fs = types.SimpleNamespace(
                PATH_SEPARATOR="\\",
                type_indicator=definitions.TYPE_INDICATOR_NTFS,
                SplitPath=lambda path: [part for part in path.split("\\") if part],
            )
            ntfs_resolver = windows_path_resolver.WindowsPathResolver(
                ntfs_like_fs, raw_mount
            )
            with self.assertRaises(errors.PathSpecError):
                ntfs_resolver.GetWindowsPath(
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_TSK,
                        location="/Windows/System32",
                        parent=raw_mount,
                    )
                )

            # Windows drive-root mount ('C:\\') resolves root with trailing
            # backslash instead of drive-relative 'C:'.
            win_root_spec = os_path_spec.OSPathSpec(location="/")
            win_root_spec.location = "C:\\"
            win_root_entry = types.SimpleNamespace(
                name="", path_spec=win_root_spec, sub_file_entries=[]
            )
            win_os_fs = types.SimpleNamespace(
                PATH_SEPARATOR="\\",
                type_indicator=definitions.TYPE_INDICATOR_OS,
                GetFileEntryByPathSpec=lambda _spec: win_root_entry,
                JoinPath=lambda segments: "\\".join(segments) or "\\",
                SplitPath=lambda path: [part for part in path.split("\\") if part],
            )
            win_drive_resolver = windows_path_resolver.WindowsPathResolver(
                win_os_fs, win_root_spec
            )
            resolved_root_location, _ = win_drive_resolver._ResolvePath("C:\\")
            self.assertEqual(resolved_root_location, "C:\\")
        finally:
            self._resolver_context.DeregisterMountPoint("WIN_MNT")


if __name__ == "__main__":
    unittest.main()
