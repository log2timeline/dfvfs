#!/usr/bin/env python3
"""Tests for the file system implementation using pyluksde."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import luksde_file_system

from tests import test_lib as shared_test_lib


class LUKSDEFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the LUKSDE file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["luks1.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._luksde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = luksde_file_system.LUKSDEFileSystem(
            self._resolver_context, self._luksde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = luksde_file_system.LUKSDEFileSystem(
            self._resolver_context, self._luksde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        result = file_system.FileEntryExistsByPathSpec(self._luksde_path_spec)
        self.assertTrue(result)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = luksde_file_system.LUKSDEFileSystem(
            self._resolver_context, self._luksde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(self._luksde_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = luksde_file_system.LUKSDEFileSystem(
            self._resolver_context, self._luksde_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        # Inline path-spec credentials are preserved on the root file entry.
        resolver.Resolver.key_chain.Empty()
        credential_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE,
            parent=self._luksde_path_spec.parent,
            password="luksde-TEST",
        )
        unlocked_fs = luksde_file_system.LUKSDEFileSystem(
            self._resolver_context, credential_path_spec
        )
        unlocked_fs.Open()
        root_entry = unlocked_fs.GetRootFileEntry()
        self.assertIsNotNone(root_entry)
        self.assertEqual(root_entry.path_spec.password, "luksde-TEST")
        file_object = root_entry.GetFileObject()
        self.assertIsNotNone(file_object)
        self.assertFalse(file_object.is_locked)


if __name__ == "__main__":
    unittest.main()
