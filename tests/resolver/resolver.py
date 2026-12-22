#!/usr/bin/env python3
"""Tests for the path specification resolver."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class ResolverTest(shared_test_lib.BaseTestCase):
    """Tests for the Resolver class."""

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


if __name__ == "__main__":
    unittest.main()
