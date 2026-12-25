#!/usr/bin/env python3
"""Tests for the path specification resolver."""

import ntpath
import os
import tempfile
import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class ResolverTest(shared_test_lib.BaseTestCase):
    """Tests for the Resolver class."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenFileEntryAndFileObjectWithMountPoint(self):
        """Tests OpenFileEntry, OpenFileObject, and OpenFileSystem with mounts."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=os_path_spec
        )
        self._resolver_context.RegisterMountPoint("image", raw_path_spec)

        mount_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="image"
        )
        ext_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/passwords.txt",
            parent=mount_path_spec,
        )

        file_entry = resolver.Resolver.OpenFileEntry(
            ext_path_spec, resolver_context=self._resolver_context
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        file_object = resolver.Resolver.OpenFileObject(
            ext_path_spec, resolver_context=self._resolver_context
        )
        self.assertIsNotNone(file_object)
        self.assertGreater(file_object.get_size(), 0)

        # Missing mount point raises MountPointError.
        bad_mount = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="unknown"
        )
        with self.assertRaises(errors.MountPointError):
            resolver.Resolver.OpenFileObject(
                bad_mount, resolver_context=self._resolver_context
            )

        # Opening a non-existent OS file wraps OSError as BackEndError.
        missing_os = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/nonexistent_dfvfs_file_path"
        )
        with self.assertRaises(errors.BackEndError):
            resolver.Resolver.OpenFileObject(
                missing_os, resolver_context=self._resolver_context
            )

    def testMountTrailingSlashSymlinkAndWindowsResolveRealPath(self):
        """Tests mounted symlink trailing slash and Windows ResolveRealPath."""
        # Case-insensitive \\?\unc\ prefix stripping.
        self.assertEqual(
            resolver.Resolver._StripWindowsExtendedPrefix(
                "\\\\?\\unc\\server\\share\\file.txt"
            ),
            "\\\\server\\share\\file.txt",
        )

        # Trailing separator on mounted OS symlink follows the symlink instead
        # of stopping at the link entry itself.
        if hasattr(os, "symlink"):
            with tempfile.TemporaryDirectory(
                ignore_cleanup_errors=True
            ) as temp_directory:
                real_dir = os.path.join(temp_directory, "real_dir")
                os.mkdir(real_dir)
                directory_link = os.path.join(temp_directory, "directory_link")
                try:
                    os.symlink(real_dir, directory_link)
                    has_symlink = True
                except (AttributeError, NotImplementedError, OSError):
                    has_symlink = False

                self._resolver_context.RegisterMountPoint(
                    "TRAIL_SYM",
                    path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS, location=temp_directory
                    ),
                )
                try:
                    mount_spec = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_MOUNT, identifier="TRAIL_SYM"
                    )
                    if has_symlink:
                        no_slash_entry = resolver.Resolver.OpenFileEntry(
                            path_spec_factory.Factory.NewPathSpec(
                                definitions.TYPE_INDICATOR_OS,
                                location=f"{os.path.sep:s}directory_link",
                                parent=mount_spec,
                            ),
                            resolver_context=self._resolver_context,
                        )
                        self.assertTrue(no_slash_entry.IsLink())

                        slash_entry = resolver.Resolver.OpenFileEntry(
                            path_spec_factory.Factory.NewPathSpec(
                                definitions.TYPE_INDICATOR_OS,
                                location=f"{os.path.sep:s}directory_link{os.path.sep:s}",
                                parent=mount_spec,
                            ),
                            resolver_context=self._resolver_context,
                        )
                        self.assertTrue(slash_entry.IsDirectory())
                        self.assertFalse(slash_entry.IsLink())

                    # ResolveMountPoint(..., preserve_os_mount=True) validates
                    # mount existence and path confinement instead of bypassing.
                    missing_mount_os = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS,
                        location=f"{os.path.sep:s}file.txt",
                        parent=path_spec_factory.Factory.NewPathSpec(
                            definitions.TYPE_INDICATOR_MOUNT, identifier="MISSING_MNT"
                        ),
                    )
                    with self.assertRaises(errors.MountPointError):
                        resolver.Resolver.ResolveMountPoint(
                            missing_mount_os,
                            resolver_context=self._resolver_context,
                            preserve_os_mount=True,
                        )

                    escape_mount_os = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS,
                        location=(
                            f"{os.path.sep:s}..{os.path.sep:s}..{os.path.sep:s}"
                            f"etc{os.path.sep:s}passwd"
                        ),
                        parent=mount_spec,
                    )
                    with self.assertRaises(errors.AccessError):
                        resolver.Resolver.ResolveMountPoint(
                            escape_mount_os,
                            resolver_context=self._resolver_context,
                            preserve_os_mount=True,
                        )
                finally:
                    self._resolver_context.DeregisterMountPoint("TRAIL_SYM")

        # Direct unit tests for Windows ResolveRealPath() incremental '..' and
        # extended-prefix handling.
        symlinks = {
            "C:\\mount\\sub\\deep": "C:\\mount\\safe\\inner",
            "\\\\server\\share\\sub\\deep": "\\\\server\\share\\safe\\inner",
        }

        def _FakeWinRealPath(path):
            """Simulates Windows ntpath.realpath() for test paths."""
            if path in symlinks:
                return symlinks[path]
            return ntpath.normpath(path)

        fake_win_path = types.SimpleNamespace(
            sep="\\",
            altsep="/",
            join=ntpath.join,
            realpath=_FakeWinRealPath,
            splitdrive=ntpath.splitdrive,
        )
        fake_win_os = types.SimpleNamespace(
            path=fake_win_path,
            getcwd=lambda: "C:\\work",
        )
        original_is_windows = resolver.Resolver._OS_IS_WINDOWS
        original_os = resolver.os
        resolver.Resolver._OS_IS_WINDOWS = True
        resolver.os = fake_win_os
        try:
            self.assertEqual(
                resolver.Resolver.ResolveRealPath("C:\\mount\\sub\\deep\\..\\target"),
                "C:\\mount\\safe\\target",
            )
            self.assertEqual(
                resolver.Resolver.ResolveRealPath("\\\\?\\C:\\mount\\sub\\deep\\.."),
                "C:\\mount\\safe",
            )
            self.assertEqual(
                resolver.Resolver.ResolveRealPath(
                    "\\\\?\\unc\\server\\share\\sub\\deep\\..\\target"
                ),
                "\\\\server\\share\\safe\\target",
            )
            self.assertEqual(
                resolver.Resolver.ResolveRealPath("C:\\"),
                "C:\\",
            )
            self.assertEqual(
                resolver.Resolver.ResolveRealPath("rel\\file.txt"),
                "C:\\work\\rel\\file.txt",
            )
        finally:
            resolver.Resolver._OS_IS_WINDOWS = original_is_windows
            resolver.os = original_os


if __name__ == "__main__":
    unittest.main()
