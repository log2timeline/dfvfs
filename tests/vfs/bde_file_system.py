#!/usr/bin/env python3
"""Tests for the file system implementation using pybde."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import bde_file_system

from tests import test_lib as shared_test_lib


class BDEFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the BDE file system."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = bde_file_system.BDEFileSystem(
            self._resolver_context, self._bde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testOpenWithNonMatchingLocation(self):
        """Test the open functionality with a location that does not match."""
        for location in ("/bde2", "/bde{00000000-0000-0000-0000-000000000000}", 123):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_BDE,
                location=location,
                parent=self._bde_path_spec.parent,
            )
            with self.subTest(location=location):
                with self.assertRaises(errors.PathSpecError):
                    resolver.Resolver.OpenFileSystem(
                        path_spec, resolver_context=self._resolver_context
                    )

        # The file system that could not be opened should not be cached.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde1",
            parent=self._bde_path_spec.parent,
        )
        file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        self.assertIsNotNone(file_system.GetRootFileEntry())

    def testOpenWithNonMatchingLocationAndCachedFileSystem(self):
        """Test the open functionality with a cached file system."""
        # Note that the resolver context only caches a file system as long as it is
        # referenced.
        file_systems = []
        for location in (None, "/bde1", "/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}"):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_BDE,
                location=location,
                parent=self._bde_path_spec.parent,
            )
            file_system = resolver.Resolver.OpenFileSystem(
                path_spec, resolver_context=self._resolver_context
            )
            self.assertIs(self._resolver_context.GetFileSystem(path_spec), file_system)
            file_systems.append(file_system)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{00000000-0000-0000-0000-000000000000}",
            parent=self._bde_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            resolver.Resolver.OpenFileSystem(
                path_spec, resolver_context=self._resolver_context
            )

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = bde_file_system.BDEFileSystem(
            self._resolver_context, self._bde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        result = file_system.FileEntryExistsByPathSpec(self._bde_path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde1",
            parent=self._bde_path_spec.parent,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}",
            parent=self._bde_path_spec.parent,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{00000000-0000-0000-0000-000000000000}",
            parent=self._bde_path_spec.parent,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertFalse(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde2",
            parent=self._bde_path_spec.parent,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertFalse(result)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = bde_file_system.BDEFileSystem(
            self._resolver_context, self._bde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(self._bde_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}",
            parent=self._bde_path_spec.parent,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{00000000-0000-0000-0000-000000000000}",
            parent=self._bde_path_spec.parent,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNone(file_entry)

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = bde_file_system.BDEFileSystem(
            self._resolver_context, self._bde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        # Inline path-spec credentials are preserved on the root file entry.
        resolver.Resolver.key_chain.Empty()
        credential_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            parent=self._bde_path_spec.parent,
            password="bde-TEST",
        )
        unlocked_fs = bde_file_system.BDEFileSystem(
            self._resolver_context, credential_path_spec
        )
        unlocked_fs.Open()
        root_entry = unlocked_fs.GetRootFileEntry()
        self.assertIsNotNone(root_entry)
        self.assertEqual(root_entry.path_spec.password, "bde-TEST")
        file_object = root_entry.GetFileObject()
        self.assertIsNotNone(file_object)
        self.assertFalse(file_object.is_locked)

        # recovery_password and startup_key are also forwarded on GetRootFileEntry.
        full_cred_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            parent=self._bde_path_spec.parent,
            password="bde-TEST",
            recovery_password="test-recovery",
            startup_key="test-startup-key",
        )
        unlocked_fs._path_spec = full_cred_spec
        full_root_entry = unlocked_fs.GetRootFileEntry()
        self.assertIsNotNone(full_root_entry)
        self.assertEqual(full_root_entry.path_spec.password, "bde-TEST")
        self.assertEqual(full_root_entry.path_spec.recovery_password, "test-recovery")
        self.assertEqual(full_root_entry.path_spec.startup_key, "test-startup-key")


if __name__ == "__main__":
    unittest.main()
