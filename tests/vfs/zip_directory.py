#!/usr/bin/env python3
"""Tests for the directory implementation using the zipfile."""

import io
import types
import unittest
import zipfile

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import zip_directory
from dfvfs.vfs import zip_file_system

from tests import test_lib as shared_test_lib


class ZIPDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the ZIP extracted file directory."""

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
        """Tests the __init__ function."""
        directory = zip_directory.ZIPDirectory(self._file_system, self._zip_path_spec)

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        directory = zip_directory.ZIPDirectory(self._file_system, self._zip_path_spec)

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 2)

    def testSyntheticZipDirectoryEntries(self):
        """Tests ZIPDirectory delegation to GetDirectoryEntries."""
        fake_file_system = types.SimpleNamespace(
            PATH_SEPARATOR="/",
            GetDirectoryEntries=lambda _location: [
                "/dir/nested/",
                "/dir/sub1.txt",
                "/dir/sub2.txt",
            ],
        )
        directory_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/dir", parent=self._os_path_spec
        )
        directory = zip_directory.ZIPDirectory(fake_file_system, directory_path_spec)
        locations = sorted(entry.location for entry in directory.entries)
        self.assertEqual(locations, ["/dir/nested/", "/dir/sub1.txt", "/dir/sub2.txt"])

    def testIndexedArchivePrefixSlashVirtualRoundTrip(self):
        """Tests ZIP indexing with '/', leading '/', prefixes, and virtual round-
        trip."""
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w") as archive:
            archive.writestr("/", b"")
            archive.writestr("/dir/file.txt", b"hello")
            archive.writestr("dir2/other.txt", b"world")

        resolver_context = context.Context()
        fake_spec = fake_path_spec.FakePathSpec(location="/test.zip")
        fake_file = fake_file_io.FakeFile(
            resolver_context, fake_spec, buffer.getvalue()
        )
        fake_file.Open()
        resolver_context.CacheFileObject(fake_spec, fake_file)

        zip_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=fake_spec
        )
        file_system = zip_file_system.ZipFileSystem(resolver_context, zip_root_spec)
        file_system.Open()
        try:
            root_entry = file_system.GetRootFileEntry()
            top_entries = {entry.name: entry for entry in root_entry.sub_file_entries}
            self.assertEqual(sorted(top_entries.keys()), ["dir", "dir2"])

            # Virtual directory PathSpec emitted by ZIPDirectory round-trips.
            directory_entry = top_entries["dir"]
            self.assertTrue(
                file_system.FileEntryExistsByPathSpec(directory_entry.path_spec)
            )
            reopened = file_system.GetFileEntryByPathSpec(directory_entry.path_spec)
            self.assertIsNotNone(reopened)

            # Listing /dir must not include phantom entries from /dir2, and
            # leading-slash regular file /dir/file.txt must remain a file.
            directory_children = list(reopened.sub_file_entries)
            self.assertEqual(len(directory_children), 1)
            self.assertEqual(directory_children[0].name, "file.txt")
            self.assertTrue(directory_children[0].IsFile())
            self.assertEqual(directory_children[0].size, 5)
        finally:
            resolver_context.Empty()

    def testEntriesGeneratorUsesArchiveIndex(self):
        """Tests that listing a directory does not scan the archive members."""
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w") as archive:
            # Note that a/sub/ is defined after a file in the directory and that
            # virtual/ and virtual/deep/ are not defined.
            for name in (
                "a/",
                "a/b.txt",
                "a/sub/c.txt",
                "a/sub/",
                "/lead/d.txt",
                "e.txt",
                "virtual/deep/f.txt",
                "virtual/deep/g.txt",
            ):
                archive.writestr(name, b"")

        parent_path_spec = fake_path_spec.FakePathSpec(location="/index.zip")
        file_object = fake_file_io.FakeFile(
            self._resolver_context, parent_path_spec, buffer.getvalue()
        )
        file_object.Open()
        self._resolver_context.CacheFileObject(parent_path_spec, file_object)

        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ZIP, location="/", parent=parent_path_spec
        )
        file_system = zip_file_system.ZipFileSystem(
            self._resolver_context, root_path_spec
        )
        file_system.Open()

        def _RaiseOnScan(*_args, **_kwargs):
            raise AssertionError("Unexpected scan of the archive members.")

        zip_file = file_system.GetZipFile()
        zip_file.infolist = _RaiseOnScan
        zip_file.namelist = _RaiseOnScan

        for location, expected_locations in (
            ("/", ["/a/", "/lead/", "/e.txt", "/virtual/"]),
            ("/a", ["/a/b.txt", "/a/sub/"]),
            ("/a/", ["/a/b.txt", "/a/sub/"]),
            ("/a/sub", ["/a/sub/c.txt"]),
            ("/lead", ["/lead/d.txt"]),
            ("/virtual", ["/virtual/deep/"]),
            ("/virtual/deep/", ["/virtual/deep/f.txt", "/virtual/deep/g.txt"]),
            ("/none", []),
        ):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_ZIP,
                location=location,
                parent=parent_path_spec,
            )
            directory = zip_directory.ZIPDirectory(file_system, path_spec)
            locations = [entry.location for entry in directory.entries]

            with self.subTest(location=location):
                self.assertEqual(locations, expected_locations)


if __name__ == "__main__":
    unittest.main()
