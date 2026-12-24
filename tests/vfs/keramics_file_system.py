#!/usr/bin/env python3
"""Tests for the file system implementation using pyfsext."""

import types
import unittest

try:
    from pykeramics import vfs as pykeramics_vfs
except ImportError:
    pykeramics_vfs = None

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

try:
    from dfvfs.vfs import keramics_directory
    from dfvfs.vfs import keramics_file_system
except ImportError:
    pykeramics_vfs = None

from tests import test_lib as shared_test_lib


@unittest.skipIf(pykeramics_vfs is None, "requires pykeramics")
class KeramicsFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the Keramics file entry."""

    # pylint: disable=protected-access

    def GetPathSpec(self, path):
        """Retrieves a path specification of the test file.

        Args:
          path (str): path of the test file within the test image.

        Returns:
          PathSpec: path specification of the test file.
        """
        image_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(image_path)

        os_location = pykeramics_vfs.VfsLocation.new_base_from_string(
            pykeramics_vfs.VfsType.OS, image_path
        )
        ext_location = os_location.new_with_layer_from_string(
            pykeramics_vfs.VfsType.EXT, path
        )
        return path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_KERAMICS, location=ext_location
        )

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        path_spec = self.GetPathSpec("/")
        file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        path_spec = self.GetPathSpec("/")
        file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = self.GetPathSpec("/passwords.txt")
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = self.GetPathSpec("/bogus.txt")
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = self.GetPathSpec("/")
        file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        file_system.Open()

        path_spec = self.GetPathSpec("/passwords.txt")
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = self.GetPathSpec("/bogus.txt")
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        path_spec = self.GetPathSpec("/")
        file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testErrorBranches(self):
        """Tests KeramicsFileSystem RuntimeError and missing root error handling."""

        def _Fail(*_args):
            """Raises RuntimeError."""
            raise RuntimeError("keramics failure")

        # _Open error paths: RuntimeError and None returned by open_file_system.
        original_resolver = pykeramics_vfs.VfsResolver
        try:
            pykeramics_vfs.VfsResolver = lambda: types.SimpleNamespace(
                open_file_system=_Fail
            )
            with self.assertRaises(errors.BackEndError):
                keramics_file_system.KeramicsFileSystem(
                    self._resolver_context, self.GetPathSpec("/")
                ).Open()

            pykeramics_vfs.VfsResolver = lambda: types.SimpleNamespace(
                open_file_system=lambda _location: None
            )
            with self.assertRaises(OSError):
                keramics_file_system.KeramicsFileSystem(
                    self._resolver_context, self.GetPathSpec("/")
                ).Open()
        finally:
            pykeramics_vfs.VfsResolver = original_resolver

        path_spec = self.GetPathSpec("/passwords.txt")
        file_system = keramics_file_system.KeramicsFileSystem(
            self._resolver_context, self.GetPathSpec("/")
        )
        file_system._keramics_file_system = types.SimpleNamespace(
            file_entry_exists=_Fail,
            get_file_entry_by_path=_Fail,
            get_root_file_entry=_Fail,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetKeramicsFileEntryByPathSpec(path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetRootFileEntry()

        file_system._keramics_file_system = types.SimpleNamespace(
            get_root_file_entry=lambda: None
        )
        self.assertIsNone(file_system.GetRootFileEntry())

        # KeramicsDirectory RuntimeError handling.
        fail_directory1 = keramics_directory.KeramicsDirectory(
            file_system,
            path_spec,
            types.SimpleNamespace(get_number_of_sub_file_entries=_Fail),
        )
        with self.assertRaises(errors.BackEndError):
            list(fail_directory1.entries)

        fail_directory2 = keramics_directory.KeramicsDirectory(
            file_system,
            path_spec,
            types.SimpleNamespace(
                get_number_of_sub_file_entries=lambda: 1,
                get_sub_file_entry_by_index=_Fail,
            ),
        )
        with self.assertRaises(errors.BackEndError):
            list(fail_directory2.entries)


if __name__ == "__main__":
    unittest.main()
