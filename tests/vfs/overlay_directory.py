#!/usr/bin/env python3
"""Tests for the Overlay directory implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import overlay_directory
from dfvfs.vfs import overlay_file_system

from tests import test_lib as shared_test_lib


class OverlayDirectoryTestWithEXT4(shared_test_lib.BaseTestCase):
    """Tests the Overlay directory on an ext4 image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["overlay_ext4.dd"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._lower_path_specs = [
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_EXT,
                location="/lower",
                parent=raw_path_spec,
            )
        ]
        self._upper_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/upper",
            parent=raw_path_spec,
        )
        self._overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        self._file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self._file_system.Open()
        self._overlay_root_entry = self._file_system.GetRootFileEntry()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = overlay_directory.OverlayDirectory(
            self._file_system, self._overlay_root_entry.path_spec
        )
        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator and GetEntriesWithFileEntries functions."""
        directory = overlay_directory.OverlayDirectory(
            self._file_system, self._overlay_root_entry.path_spec
        )
        self.assertIsNotNone(directory)

        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 5)
        self.assertEqual(
            [
                (
                    path_spec.location,
                    base_entry.path_spec.location,
                    base_entry.path_spec.inode,
                )
                for path_spec, base_entry in entries_with_base
            ],
            [
                ("/c.txt", "/upper/c.txt", 25),
                ("/testdir", "/upper/testdir", 26),
                ("/newdir", "/upper/newdir", 28),
                ("/replacedir", "/upper/replacedir", 30),
                ("/a.txt", "/lower/a.txt", 16),
            ],
        )

        overlay_path = self._file_system.NewOverlayPathSpec("/replacedir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 1)
        self.assertEqual(entries_with_base[0][0].location, "/replacedir/replace2.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location,
            "/upper/replacedir/replace2.txt",
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 32)

        overlay_path = self._file_system.NewOverlayPathSpec("/newdir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 1)
        self.assertEqual(entries_with_base[0][0].location, "/newdir/e.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location, "/upper/newdir/e.txt"
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 29)

        overlay_path = self._file_system.NewOverlayPathSpec("/testdir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 2)
        self.assertEqual(entries_with_base[0][0].location, "/testdir/d.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location, "/upper/testdir/d.txt"
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 27)
        self.assertEqual(entries_with_base[1][0].location, "/testdir/b.txt")
        self.assertEqual(
            entries_with_base[1][1].path_spec.location, "/lower/testdir/b.txt"
        )
        self.assertEqual(entries_with_base[1][1].path_spec.inode, 23)

        # Whited-out directory yields no entries.
        deleted_dir = overlay_directory.OverlayDirectory(
            self._file_system, self._file_system.NewOverlayPathSpec("/deletedir")
        )
        self.assertEqual(list(deleted_dir.entries), [])

        # Regular file yields no entries.
        file_dir = overlay_directory.OverlayDirectory(
            self._file_system, self._file_system.NewOverlayPathSpec("/c.txt")
        )
        self.assertEqual(list(file_dir.entries), [])


class OverlayDirectoryTestWithXFS(shared_test_lib.BaseTestCase):
    """Tests the Overlay directory on an XFS image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["overlay_xfs.dd"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._lower_path_specs = [
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_XFS,
                location="/lower",
                parent=raw_path_spec,
            )
        ]
        self._upper_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_XFS,
            location="/upper",
            parent=raw_path_spec,
        )
        self._overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        self._file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self._file_system.Open()
        self._overlay_root_entry = self._file_system.GetRootFileEntry()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = overlay_directory.OverlayDirectory(
            self._file_system, self._overlay_root_entry.path_spec
        )
        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator and GetEntriesWithFileEntries functions."""
        directory = overlay_directory.OverlayDirectory(
            self._file_system, self._overlay_root_entry.path_spec
        )
        self.assertIsNotNone(directory)

        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 5)
        self.assertEqual(
            [
                (
                    path_spec.location,
                    base_entry.path_spec.location,
                    base_entry.path_spec.inode,
                )
                for path_spec, base_entry in entries_with_base
            ],
            [
                ("/c.txt", "/upper/c.txt", 11088),
                ("/testdir", "/upper/testdir", 11089),
                ("/newdir", "/upper/newdir", 11091),
                ("/replacedir", "/upper/replacedir", 11093),
                ("/a.txt", "/lower/a.txt", 11079),
            ],
        )

        overlay_path = self._file_system.NewOverlayPathSpec("/replacedir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 1)
        self.assertEqual(entries_with_base[0][0].location, "/replacedir/replace2.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location,
            "/upper/replacedir/replace2.txt",
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 11095)

        overlay_path = self._file_system.NewOverlayPathSpec("/newdir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 1)
        self.assertEqual(entries_with_base[0][0].location, "/newdir/e.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location, "/upper/newdir/e.txt"
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 11092)

        overlay_path = self._file_system.NewOverlayPathSpec("/testdir")
        directory = overlay_directory.OverlayDirectory(self._file_system, overlay_path)
        entries_with_base = list(directory.GetEntriesWithFileEntries())
        self.assertEqual(len(entries_with_base), 2)
        self.assertEqual(entries_with_base[0][0].location, "/testdir/d.txt")
        self.assertEqual(
            entries_with_base[0][1].path_spec.location, "/upper/testdir/d.txt"
        )
        self.assertEqual(entries_with_base[0][1].path_spec.inode, 11090)
        self.assertEqual(entries_with_base[1][0].location, "/testdir/b.txt")
        self.assertEqual(
            entries_with_base[1][1].path_spec.location, "/lower/testdir/b.txt"
        )
        self.assertEqual(entries_with_base[1][1].path_spec.inode, 11086)


if __name__ == "__main__":
    unittest.main()
