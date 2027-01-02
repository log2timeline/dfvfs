#!/usr/bin/env python3
"""Tests for the directory implementation using the CPIOArchiveFile."""

import types
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import cpio_directory
from dfvfs.vfs import cpio_file_system

from tests import test_lib as shared_test_lib


class CPIODirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the CPIO directory."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=self._os_path_spec,
        )

        self._file_system = cpio_file_system.CPIOFileSystem(
            self._resolver_context, self._cpio_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = cpio_directory.CPIODirectory(
            self._file_system, self._cpio_path_spec
        )

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/",
            parent=self._os_path_spec,
        )
        directory = cpio_directory.CPIODirectory(self._file_system, root_path_spec)

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].location, "/syslog")

        # Listing a non-directory entry does not yield itself.
        file_directory = cpio_directory.CPIODirectory(
            self._file_system, self._cpio_path_spec
        )
        self.assertEqual(list(file_directory.entries), [])

    def testVirtualSubDirectoriesAndSkip(self):
        """Tests CPIODirectory virtual subdirectory yielding and empty path skipping."""
        directory_map = {
            "/": ["/sub", "/top.txt"],
            "/sub": ["/sub/b.txt", "/sub/nested"],
        }
        fake_file_system = types.SimpleNamespace(
            PATH_SEPARATOR="/",
            GetDirectoryEntries=lambda location: list(directory_map.get(location, [])),
        )
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=self._os_path_spec
        )
        directory = cpio_directory.CPIODirectory(fake_file_system, root_path_spec)
        locations = sorted(entry.location for entry in directory.entries)
        self.assertEqual(locations, ["/sub", "/top.txt"])

        # Explicit directory does not yield itself, and nested virtual dir
        # preserves its parent path.
        sub_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/sub", parent=self._os_path_spec
        )
        sub_directory = cpio_directory.CPIODirectory(fake_file_system, sub_path_spec)
        sub_locations = sorted(entry.location for entry in sub_directory.entries)
        self.assertEqual(sub_locations, ["/sub/b.txt", "/sub/nested"])

    def testEntriesGeneratorUsesArchiveIndex(self):
        """Tests that listing a directory does not scan the archive members."""

        def _CreateNewcEntry(path, mode=0o100644):
            """Creates a new ASCII (newc) CPIO archive entry without data."""
            path_data = f"{path:s}\x00".encode("ascii")
            values = [0, mode, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(path_data), 0]
            entry_data = b"070701" + b"".join(b"%08x" % value for value in values)
            entry_data += path_data
            return entry_data + bytes(-len(entry_data) % 4)

        # Note that f/ and f/g/ are not defined.
        file_data = b"".join(
            [
                _CreateNewcEntry("a", mode=0o040755),
                _CreateNewcEntry("a/b.txt"),
                _CreateNewcEntry("a/c.txt"),
                _CreateNewcEntry("f/g/d.txt"),
                _CreateNewcEntry("e.txt"),
                _CreateNewcEntry("TRAILER!!!", mode=0),
            ]
        )
        parent_path_spec = fake_path_spec.FakePathSpec(location="/index.cpio")
        file_object = fake_file_io.FakeFile(
            self._resolver_context, parent_path_spec, file_data
        )
        file_object.Open()
        self._resolver_context.CacheFileObject(parent_path_spec, file_object)

        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO, location="/", parent=parent_path_spec
        )
        file_system = cpio_file_system.CPIOFileSystem(
            self._resolver_context, root_path_spec
        )
        file_system.Open()

        def _RaiseOnScan(*_args, **_kwargs):
            raise AssertionError("Unexpected scan of the archive members.")

        cpio_archive_file = file_system.GetCPIOArchiveFile()
        setattr(cpio_archive_file, "GetFileEntries", _RaiseOnScan)

        for location, expected_locations in (
            ("/", ["/a", "/f", "/e.txt"]),
            ("/a", ["/a/b.txt", "/a/c.txt"]),
            ("/a/", ["/a/b.txt", "/a/c.txt"]),
            ("/f", ["/f/g"]),
            ("/f/g", ["/f/g/d.txt"]),
            ("/none", []),
        ):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_CPIO,
                location=location,
                parent=parent_path_spec,
            )
            directory = cpio_directory.CPIODirectory(file_system, path_spec)
            locations = [entry.location for entry in directory.entries]

            with self.subTest(location=location):
                self.assertEqual(locations, expected_locations)


if __name__ == "__main__":
    unittest.main()
