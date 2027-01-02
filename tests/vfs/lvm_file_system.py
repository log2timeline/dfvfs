#!/usr/bin/env python3
"""Tests for a file system implementation using pyvslvm."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import lvm_file_system

from tests import test_lib as shared_test_lib


class CountingLVMFileSystem(lvm_file_system.LVMFileSystem):
    """LVM file system that counts the volume index lookups for testing.

    Attributes:
      number_of_lookups (int): number of volume index lookups.
    """

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self.number_of_lookups = 0

    def GetVolumeIndexByPathSpec(self, path_spec):
        """Retrieves the volume index for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          int: volume index or None if the index cannot be determined.
        """
        self.number_of_lookups += 1
        return super().GetVolumeIndexByPathSpec(path_spec)


class LVMFileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the LVM file system."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._lvm_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=self._raw_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    # vslvminfo lvm.raw
    #
    # Linux Logical Volume Manager (LVM) information:
    # Volume Group (VG):
    #   Name:                         test_volume_group
    #   Identifier:                   SN0dH9-7Eic-NCvi-WHj8-76G8-za0g-iJobeq
    #   Sequence number:              2
    #   Extent size:                  4.0 MiB (4194304 bytes)
    #   Number of physical volumes:   1
    #   Number of logical volumes:    1
    #
    # Physical Volume (PV): 1
    #   Name:                         pv0
    #   Identifier:                   K994MB-Sn1r-7rpS-hQEW-DgUP-87Dr-9d0MFa
    #   Device path:                  /dev/loop0
    #   Volume size:                  8.0 MiB (8388608 bytes)
    #
    # Logical Volume (LV): 1
    #   Name:                         test_logical_volume
    #   Identifier:                   0MUZZr-7jgO-iFwW-sSG3-Rb8W-w5td-qAOF8e
    #   Number of segments:           1
    #   Segment: 1
    #     Offset:                     0x00000000 (0)
    #     Size:                       4.0 MiB (4194304 bytes)
    #     Number of stripes:          1
    #     Stripe: 1
    #       Physical volume:          pv0
    #       Data area offset:         0x00000000 (0)

    def testOpenAndClose(self):
        """Test the open and close functionality."""
        file_system = lvm_file_system.LVMFileSystem(
            self._resolver_context, self._lvm_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Test the file entry exists by path specification functionality."""
        file_system = lvm_file_system.LVMFileSystem(
            self._resolver_context, self._lvm_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=self._raw_path_spec
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec, volume_index=0
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm1", parent=self._raw_path_spec
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{UbmaM4-4OCn-m0mb-uw5D-kCjp-2hi1-M6kWCX}",
            parent=self._raw_path_spec,
        )
        self.assertTrue(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec, volume_index=9
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm0", parent=self._raw_path_spec
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm9", parent=self._raw_path_spec
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{bogus}",
            parent=self._raw_path_spec,
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

        # Test with a location that is not a string.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location=123, parent=self._raw_path_spec
        )
        self.assertFalse(file_system.FileEntryExistsByPathSpec(path_spec))

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = lvm_file_system.LVMFileSystem(
            self._resolver_context, self._lvm_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=self._raw_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec, volume_index=0
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "lvm1")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm1", parent=self._raw_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "lvm1")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{UbmaM4-4OCn-m0mb-uw5D-kCjp-2hi1-M6kWCX}",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "lvm2")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec, volume_index=9
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm0", parent=self._raw_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm9", parent=self._raw_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{bogus}",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

        # Test with a location that is not a string.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location=123, parent=self._raw_path_spec
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNone(file_entry)

    def testGetFileEntryByPathSpecLookups(self):
        """Tests GetFileEntryByPathSpec determines the volume index once."""
        file_system = CountingLVMFileSystem(self._resolver_context, self._lvm_path_spec)
        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{UbmaM4-4OCn-m0mb-uw5D-kCjp-2hi1-M6kWCX}",
            parent=self._raw_path_spec,
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 4194304)
        self.assertEqual(file_system.number_of_lookups, 1)

    def testGetRootFileEntry(self):
        """Test the get root file entry functionality."""
        file_system = lvm_file_system.LVMFileSystem(
            self._resolver_context, self._lvm_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        file_entry = file_system.GetRootFileEntry()

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")

    def testGetVolumeIndexByPathSpec(self):
        """Tests the GetVolumeIndexByPathSpec function."""
        file_system = lvm_file_system.LVMFileSystem(
            self._resolver_context, self._lvm_path_spec
        )
        self.assertIsNotNone(file_system)

        file_system.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm2", parent=self._raw_path_spec
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{EMfcGR-KAOf-VrvI-yqth-fmz0-Ylmx-xepAJq}",
            parent=self._raw_path_spec,
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertEqual(volume_index, 0)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{UbmaM4-4OCn-m0mb-uw5D-kCjp-2hi1-M6kWCX}",
            parent=self._raw_path_spec,
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=self._raw_path_spec, volume_index=1
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm2",
            parent=self._raw_path_spec,
            volume_index=1,
        )

        self.assertIsNotNone(path_spec)

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm", parent=self._raw_path_spec
        )

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/lvm0", parent=self._raw_path_spec
        )

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{bogus}",
            parent=self._raw_path_spec,
        )

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            location="/lvm{}",
            parent=self._raw_path_spec,
        )

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)

        # Test with a location that is not a string.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location=123, parent=self._raw_path_spec
        )

        volume_index = file_system.GetVolumeIndexByPathSpec(path_spec)
        self.assertIsNone(volume_index)


if __name__ == "__main__":
    unittest.main()
