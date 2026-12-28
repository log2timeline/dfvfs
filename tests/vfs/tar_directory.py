#!/usr/bin/env python3
"""Tests for the directory implementation using the tarfile."""

import io
import tarfile
import types
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import tar_directory
from dfvfs.vfs import tar_file_system

from tests import test_lib as shared_test_lib


class TARDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the TAR extracted directory."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["tar", "syslog.tar"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=self._os_path_spec
        )

        self._file_system = tar_file_system.TARFileSystem(
            self._resolver_context, self._tar_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = tar_directory.TARDirectory(self._file_system, self._tar_path_spec)

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        directory = tar_directory.TARDirectory(self._file_system, self._tar_path_spec)

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 1)

    def testSyntheticTARDirectoryEntries(self):
        """Tests TARDirectory delegation to GetDirectoryEntries."""
        fake_file_system = types.SimpleNamespace(
            PATH_SEPARATOR="/",
            GetDirectoryEntries=lambda _location: ["/dir/a.txt", "/dir/nested"],
        )
        directory_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/dir", parent=self._os_path_spec
        )
        directory = tar_directory.TARDirectory(fake_file_system, directory_path_spec)
        locations = sorted(entry.location for entry in directory.entries)
        self.assertEqual(locations, ["/dir/a.txt", "/dir/nested"])

    def testIndexedArchivePrefixSlashAndLeadingSlashMembers(self):
        """Tests TAR indexing with '/', leading '/', and prefix-sharing folders."""
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            root_info = tarfile.TarInfo(name="/")
            root_info.type = tarfile.DIRTYPE
            archive.addfile(root_info)

            for name, payload in (
                ("/dir/file.txt", b"hello"),
                ("dir2/other.txt", b"world"),
            ):
                info = tarfile.TarInfo(name=name)
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))

        resolver_context = context.Context()
        fake_spec = fake_path_spec.FakePathSpec(location="/test.tar")
        fake_file = fake_file_io.FakeFile(
            resolver_context, fake_spec, buffer.getvalue()
        )
        fake_file.Open()
        resolver_context.CacheFileObject(fake_spec, fake_file)

        tar_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/", parent=fake_spec
        )
        file_system = tar_file_system.TARFileSystem(resolver_context, tar_root_spec)
        file_system.Open()
        try:
            root_entry = file_system.GetRootFileEntry()
            top_entries = {entry.name: entry for entry in root_entry.sub_file_entries}
            self.assertEqual(sorted(top_entries.keys()), ["dir", "dir2"])

            # Listing /dir must not include phantom entries from /dir2, and
            # leading-slash regular file /dir/file.txt must remain a file.
            directory_children = list(top_entries["dir"].sub_file_entries)
            self.assertEqual(len(directory_children), 1)
            self.assertEqual(directory_children[0].name, "file.txt")
            self.assertTrue(directory_children[0].IsFile())
            self.assertEqual(directory_children[0].size, 5)
        finally:
            resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
