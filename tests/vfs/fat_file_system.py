#!/usr/bin/env python3
"""Tests for the file system implementation using pyfsfat."""

import os
import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import fat_file_system

from tests import test_lib as shared_test_lib


class FATFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the FAT file entry."""

    # pylint: disable=protected-access

    _IDENTIFIER_PASSWORDS_TXT = 0x1A80

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["fat12.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._fat_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT, location="\\", parent=self._raw_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInternalGetDirectoryByLocation(self):
        """Tests the _GetDirectoryByLocation function."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        file_system.Open()

        fsfat_file_entry, sub_file_entry_indexes = file_system._GetDirectoryByLocation(
            "\\a_directory"
        )
        self.assertEqual(fsfat_file_entry.name, "a_directory")
        self.assertIn("another_file", sub_file_entry_indexes)

        self.assertIsNone(file_system._GetDirectoryByLocation("\\bogus"))

        # Test with a file entry that is not a directory.
        self.assertIsNone(file_system._GetDirectoryByLocation("\\passwords.txt"))
        self.assertNotIn("\\passwords.txt", file_system._directories_cache)

        # Test with a directory that has too many entries to cache the names.
        file_system._directories_cache.clear()
        setattr(file_system, "_MAXIMUM_CACHED_DIRECTORY_ENTRIES", 1)

        directory = file_system._GetDirectoryByLocation("\\")
        self.assertEqual(directory, (None, {}))
        self.assertEqual(file_system._directories_cache, {"\\": directory})

        fsfat_file_entry = file_system._GetFATFileEntryByLocation(
            "\\a_directory\\another_file"
        )
        self.assertEqual(fsfat_file_entry.name, "another_file")

        setattr(file_system, "_MAXIMUM_CACHED_DIRECTORY_ENTRIES", 65536)

        # Test with a file entry that cannot be read.
        def _GetSubFileEntry(index):
            if index == 0:
                raise OSError("Unable to retrieve sub file entry")
            return types.SimpleNamespace(name=f"file{index:d}")

        directory = types.SimpleNamespace(
            file_attribute_flags=None,
            get_sub_file_entry=_GetSubFileEntry,
            number_of_sub_file_entries=3,
        )
        file_system._directories_cache.clear()
        file_system._fsfat_volume = types.SimpleNamespace(
            close=lambda: None, get_file_entry_by_path=lambda location: directory
        )
        _, sub_file_entry_indexes = file_system._GetDirectoryByLocation("\\")
        self.assertEqual(sub_file_entry_indexes, {"file1": 1, "file2": 2})

    def testInternalGetFATFileEntryByLocation(self):
        """Tests the _GetFATFileEntryByLocation function."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        file_system.Open()

        location = "\\a_directory\\another_file"
        fsfat_file_entry = file_system._GetFATFileEntryByLocation(location)
        self.assertEqual(fsfat_file_entry.name, "another_file")
        self.assertEqual(
            fsfat_file_entry.identifier,
            file_system.GetFATVolume().get_file_entry_by_path(location).identifier,
        )
        self.assertEqual(list(file_system._directories_cache), ["\\", "\\a_directory"])

        # A file entry in a cached directory is not opened by path.
        fsfat_volume = file_system._fsfat_volume
        file_system._fsfat_volume = types.SimpleNamespace(
            close=lambda: None, get_file_entry_by_path=lambda location: None
        )
        fsfat_file_entry = file_system._GetFATFileEntryByLocation(location)
        file_system._fsfat_volume = fsfat_volume
        self.assertIsNotNone(fsfat_file_entry)
        self.assertEqual(fsfat_file_entry.name, "another_file")

        # File entries are not shared, since these have a current offset.
        other_fsfat_file_entry = file_system._GetFATFileEntryByLocation(location)
        self.assertIsNot(fsfat_file_entry, other_fsfat_file_entry)
        fsfat_file_entry.seek_offset(4, os.SEEK_SET)
        self.assertEqual(other_fsfat_file_entry.get_offset(), 0)

        # A location that differs in case is not in the cache.
        fsfat_file_entry = file_system._GetFATFileEntryByLocation(
            "\\A_DIRECTORY\\ANOTHER_FILE"
        )
        self.assertEqual(fsfat_file_entry.identifier, other_fsfat_file_entry.identifier)

        for location in (
            "\\a_directory\\bogus",
            "\\bogus\\another_file",
            "\\passwords.txt\\bogus",
            "\\\\passwords.txt",
            "\\a_directory\\\\another_file",
        ):
            self.assertIsNone(file_system._GetFATFileEntryByLocation(location))

        # Test with a cache of a single directory.
        setattr(file_system, "_MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES", 1)
        file_system._directories_cache.clear()

        fsfat_file_entry = file_system._GetFATFileEntryByLocation(
            "\\a_directory\\another_file"
        )
        self.assertEqual(fsfat_file_entry.name, "another_file")
        self.assertEqual(list(file_system._directories_cache), ["\\a_directory"])

        file_system._Close()
        self.assertEqual(len(file_system._directories_cache), 0)

    def testLookupWithDeepLocation(self):
        """Tests the lookup functions with a location with many path segments."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        file_system.Open()

        for location in ("\\a" * 2000, "\\a_directory" + "\\a" * 2000):
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAT,
                location=location,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))
            self.assertIsNone(file_system.GetFATFileEntryByPathSpec(path_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(path_spec))

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertTrue(result)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\bogus.txt",
            parent=self._raw_path_spec,
        )
        result = file_system.FileEntryExistsByPathSpec(path_spec)
        self.assertFalse(result)

        for bad_identifier in (
            -1,
            False,
            True,
            float(file_system._root_directory_identifier),
            (1 << 64) + self._IDENTIFIER_PASSWORDS_TXT,
        ):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAT,
                identifier=bad_identifier,
                parent=self._raw_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFATFileEntryByPathSpec(bad_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        # There is no way to determine the file_entry.name without a location string
        # in the path_spec or retrieving the file_entry from its parent.

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\bogus.txt",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNone(file_entry)

        # Missing location paired with root identifier returns None.
        missing_with_root_identifier = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            identifier=file_system._root_directory_identifier,
            location="\\bogus.txt",
            parent=self._raw_path_spec,
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(missing_with_root_identifier)
        )
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(missing_with_root_identifier)
        )

    # TODO: add tests for GetFATFileEntryByPathSpec function.

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testEdgeCasesAndErrors(self):
        """Tests FATFileSystem error handling and GetFATFileEntryByPathSpec."""
        file_system = fat_file_system.FATFileSystem(
            self._resolver_context, self._fat_path_spec
        )
        file_system.Open()

        identifier_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(identifier_path_spec))
        self.assertIsNotNone(
            file_system.GetFATFileEntryByPathSpec(identifier_path_spec)
        )

        location_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\passwords.txt",
            parent=self._raw_path_spec,
        )
        self.assertIsNotNone(file_system.GetFATFileEntryByPathSpec(location_path_spec))

        with self.assertRaises(errors.PathSpecError):
            file_system.GetFATFileEntryByPathSpec(types.SimpleNamespace())

        def _FailVolume(*_args):
            """Raises OSError."""
            raise OSError("fat io error")

        file_system._fsfat_volume = types.SimpleNamespace(
            get_file_entry_by_path=_FailVolume,
            get_file_entry_by_identifier=_FailVolume,
        )
        file_system._directories_cache.clear()

        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(location_path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(location_path_spec)


if __name__ == "__main__":
    unittest.main()
