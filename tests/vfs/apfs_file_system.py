#!/usr/bin/env python3
"""Tests for the file system implementation using pyfsapfs."""

import types
import unittest

from dfvfs.lib import apfs_helper
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import apfs_file_system

from tests import test_lib as shared_test_lib


class APFSFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the APFS file entry."""

    # pylint: disable=protected-access

    _IDENTIFIER_PASSWORDS_TXT = 20

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._apfs_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS_CONTAINER,
            location="/apfs1",
            parent=test_raw_path_spec,
        )
        self._apfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/",
            parent=self._apfs_container_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._apfs_container_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/bogus.txt",
            parent=self._apfs_container_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        for bad_identifier in (
            -1,
            True,
            (1 << 64) + self._IDENTIFIER_PASSWORDS_TXT,
            (1 << 64) + file_system.ROOT_DIRECTORY_IDENTIFIER,
        ):
            bad_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_APFS,
                identifier=bad_identifier,
                parent=self._apfs_container_path_spec,
            )
            self.assertFalse(file_system.FileEntryExistsByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetFileEntryByPathSpec(bad_spec))
            self.assertIsNone(file_system.GetAPFSFileEntryByPathSpec(bad_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._apfs_container_path_spec,
        )

        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        # There is no way to determine the file_entry.name without a location string
        # in the path_spec or retrieving the file_entry from its parent.

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._apfs_container_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "passwords.txt")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/bogus.txt",
            parent=self._apfs_container_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        # Missing location paired with root identifier returns None (consistent
        # with FileEntryExistsByPathSpec).
        missing_with_root_identifier = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            identifier=file_system.ROOT_DIRECTORY_IDENTIFIER,
            location="/bogus.txt",
            parent=self._apfs_container_path_spec,
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(missing_with_root_identifier)
        )
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(missing_with_root_identifier)
        )

    # TODO: add tests for GetAPFSFileEntryByPathSpec function.

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testEdgeCasesAndErrors(self):
        """Tests APFSFileSystem error handling and GetAPFSFileEntryByPathSpec."""
        # Non-APFS-container parent raises PathSpecError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/",
            parent=self._apfs_container_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            apfs_file_system.APFSFileSystem(
                self._resolver_context, test_path_spec
            ).Open()

        # Missing APFS volume and unlock failures raise OSError.
        original_open_file_system = resolver.Resolver.OpenFileSystem
        original_unlock = apfs_helper.APFSUnlockVolume
        try:
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    GetAPFSVolumeByPathSpec=lambda _path_spec: None
                )
            )
            with self.assertRaises(OSError):
                apfs_file_system.APFSFileSystem(
                    self._resolver_context, self._apfs_path_spec
                ).Open()

            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    GetAPFSVolumeByPathSpec=lambda _path_spec: object()
                )
            )
            apfs_helper.APFSUnlockVolume = lambda _volume, _path_spec, _key_chain: False
            with self.assertRaises(OSError):
                apfs_file_system.APFSFileSystem(
                    self._resolver_context, self._apfs_path_spec
                ).Open()

            def _RaiseOSError(_volume, _path_spec, _key_chain):
                """Raises OSError."""
                raise OSError("unlock err")

            apfs_helper.APFSUnlockVolume = _RaiseOSError
            with self.assertRaises(OSError):
                apfs_file_system.APFSFileSystem(
                    self._resolver_context, self._apfs_path_spec
                ).Open()
        finally:
            resolver.Resolver.OpenFileSystem = original_open_file_system
            apfs_helper.APFSUnlockVolume = original_unlock

        # FileEntryExistsByPathSpec / GetFileEntryByPathSpec OSError -> BackEndError,
        # and GetAPFSFileEntryByPathSpec by location, identifier, and missing both.
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        file_system.Open()

        identifier_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._apfs_container_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(identifier_path_spec))
        self.assertIsNotNone(
            file_system.GetAPFSFileEntryByPathSpec(identifier_path_spec)
        )

        location_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS,
            location="/passwords.txt",
            parent=self._apfs_container_path_spec,
        )
        self.assertIsNotNone(file_system.GetAPFSFileEntryByPathSpec(location_path_spec))

        with self.assertRaises(errors.PathSpecError):
            file_system.GetAPFSFileEntryByPathSpec(types.SimpleNamespace())

        def _FailVolume(*_args):
            """Raises OSError."""
            raise OSError("apfs io error")

        file_system._fsapfs_volume = types.SimpleNamespace(
            get_file_entry_by_path=_FailVolume,
            get_file_entry_by_identifier=_FailVolume,
        )
        with self.assertRaises(errors.BackEndError):
            file_system.FileEntryExistsByPathSpec(location_path_spec)
        with self.assertRaises(errors.BackEndError):
            file_system.GetFileEntryByPathSpec(location_path_spec)

    def testTimestamps(self):
        """Tests the modification_time and unmount_time properties."""
        file_system = apfs_file_system.APFSFileSystem(
            self._resolver_context, self._apfs_path_spec
        )
        file_system.Open()

        # Synthetic volume object exposing APFS nanosecond timestamps.
        file_system._fsapfs_volume = types.SimpleNamespace(
            get_modification_time_as_integer=lambda: 1626962851000000000,
            get_unmount_time_as_integer=lambda: 1626962852000000000,
        )
        self.assertIsNotNone(file_system.modification_time)
        self.assertEqual(
            file_system.modification_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:31.000000000+00:00",
        )
        self.assertIsNotNone(file_system.unmount_time)
        self.assertEqual(
            file_system.unmount_time.CopyToDateTimeStringISO8601(),
            "2021-07-22T14:07:32.000000000+00:00",
        )

        # Unset (0) and missing getters return None.
        file_system._fsapfs_volume = types.SimpleNamespace(
            get_modification_time_as_integer=lambda: 0
        )
        self.assertIsNone(file_system.modification_time)
        self.assertIsNone(file_system.unmount_time)


if __name__ == "__main__":
    unittest.main()
