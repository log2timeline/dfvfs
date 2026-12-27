#!/usr/bin/env python3
"""Tests for the root only file system implementation."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import file_entry
from dfvfs.vfs import root_only_file_system

from tests import test_lib as shared_test_lib


class _TestRootFileEntry(file_entry.FileEntry):
    """Minimal file entry for testing RootOnlyFileSystem."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_DATA_RANGE

    def _GetDirectory(self):
        """Retrieves a directory."""
        return None

    def _GetStatAttribute(self):
        """Retrieves a stat attribute."""
        return None

    def _GetSubFileEntries(self):
        """Retrieves sub file entries."""
        return iter(())

    @property
    def name(self):
        """str: name of the file entry."""
        return ""


class _TestRootOnlyFileSystem(root_only_file_system.RootOnlyFileSystem):
    """Concrete RootOnlyFileSystem subclass for unit tests."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_DATA_RANGE

    _FILE_ENTRY_CLASS = _TestRootFileEntry

    def GetRootFileEntry(self):
        """Retrieves the root file entry."""
        return self.GetFileEntryByPathSpec(self._path_spec)


class _FallbackRootOnlyFileSystem(root_only_file_system.RootOnlyFileSystem):
    """RootOnlyFileSystem subclass relying on GetRootFileEntry()."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_DATA_RANGE

    def GetRootFileEntry(self):
        """Retrieves the root file entry."""
        return _TestRootFileEntry(
            self._resolver_context,
            self,
            self._path_spec,
            is_root=True,
            is_virtual=True,
        )


class RootOnlyFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests for the root only file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        self._parent_a = fake_path_spec.FakePathSpec(location="/disk_a.raw")
        self._parent_b = fake_path_spec.FakePathSpec(location="/disk_b.raw")
        self._range_spec_a = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=self._parent_a,
            range_offset=10,
            range_size=20,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenWithoutParentRaisesPathSpecError(self):
        """Tests that _Open raises PathSpecError when parent is missing."""
        no_parent_spec = fake_path_spec.FakePathSpec(location="/orphan")
        file_system = _TestRootOnlyFileSystem(self._resolver_context, no_parent_spec)
        with self.assertRaises(errors.PathSpecError):
            file_system.Open()

    def testFileEntryExistsAndGetFileEntryByPathSpec(self):
        """Tests exact path specification matching on RootOnlyFileSystem."""
        file_system = _TestRootOnlyFileSystem(
            self._resolver_context, self._range_spec_a
        )
        file_system.Open()

        # Exact matching path spec succeeds.
        same_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=self._parent_a,
            range_offset=10,
            range_size=20,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(same_spec))
        entry = file_system.GetFileEntryByPathSpec(same_spec)
        self.assertIsNotNone(entry)
        self.assertTrue(entry.IsRoot())
        self.assertTrue(entry.IsVirtual())

        # Unrelated parent, offset, type indicator, or None are rejected.
        different_parent_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=self._parent_b,
            range_offset=10,
            range_size=20,
        )
        different_range_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=self._parent_a,
            range_offset=100,
            range_size=20,
        )
        for bad_spec in (
            None,
            self._parent_a,
            different_parent_spec,
            different_range_spec,
            types.SimpleNamespace(type_indicator=definitions.TYPE_INDICATOR_DATA_RANGE),
        ):
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))

        # Fallback subclass without _FILE_ENTRY_CLASS delegates to GetRootFileEntry.
        fallback_fs = _FallbackRootOnlyFileSystem(
            self._resolver_context, self._range_spec_a
        )
        fallback_fs.Open()
        self.assertIsNotNone(fallback_fs.GetFileEntryByPathSpec(same_spec))
        self.assertIsNone(fallback_fs.GetFileEntryByPathSpec(different_parent_spec))

        # Cached RootOnlyFileSystem matches both direct and MountPathSpec parents
        # pointing to the same underlying target.
        self._resolver_context.RegisterMountPoint("DISK_A", self._parent_a)
        try:
            mount_parent = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="DISK_A"
            )
            mounted_range_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_DATA_RANGE,
                parent=mount_parent,
                range_offset=10,
                range_size=20,
            )
            self.assertTrue(file_system.FileEntryExistsByPathSpec(mounted_range_spec))
            self.assertIsNotNone(file_system.GetFileEntryByPathSpec(mounted_range_spec))

            mounted_fs = _TestRootOnlyFileSystem(
                self._resolver_context, mounted_range_spec
            )
            mounted_fs.Open()
            self.assertTrue(mounted_fs.FileEntryExistsByPathSpec(same_spec))
            self.assertFalse(
                mounted_fs.FileEntryExistsByPathSpec(different_parent_spec)
            )
        finally:
            self._resolver_context.DeregisterMountPoint("DISK_A")


if __name__ == "__main__":
    unittest.main()
