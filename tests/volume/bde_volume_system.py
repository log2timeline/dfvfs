#!/usr/bin/env python3
"""Tests for the BitLocker Drive Encryption (BDE) volume system."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.volume import bde_volume_system

from tests import test_lib as shared_test_lib


class BDEVolumeSystemTest(shared_test_lib.BaseTestCase):
    """Tests the BitLocker Drive Encryption (BDE) volume system."""

    _BDE_PASSWORD = "bde-TEST"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        resolver.Resolver.key_chain.Empty()

    def testIterateVolumes(self):
        """Test the iterate volumes functionality."""
        bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=self._os_path_spec
        )
        volume_system = bde_volume_system.BDEVolumeSystem()

        volume_system.Open(bde_path_spec)

        self.assertEqual(volume_system.number_of_sections, 0)
        self.assertEqual(volume_system.number_of_volumes, 1)

        self.assertEqual(volume_system.volume_identifiers, ["bde1"])

        volume = volume_system.GetVolumeByIndex(0)
        self.assertIsNotNone(volume)

        # Note that the size of a locked BDE volume cannot be determined.
        self.assertEqual(volume.number_of_extents, 0)
        self.assertEqual(volume.number_of_attributes, 1)
        self.assertEqual(volume.identifier, "bde1")

        expected_value = "b1454b16-2fe6-4668-a9fa-ad1e84ba88db"
        volume_attribute = volume.GetAttribute("identifier")
        self.assertIsNotNone(volume_attribute)
        self.assertEqual(volume_attribute.value, expected_value)

        volume = volume_system.GetVolumeByIndex(99)
        self.assertIsNone(volume)

    def testIterateVolumesUnlocked(self):
        """Test the iterate volumes functionality on an unlocked volume."""
        bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}",
            parent=self._os_path_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            bde_path_spec, "password", self._BDE_PASSWORD
        )

        volume_system = bde_volume_system.BDEVolumeSystem()

        volume_system.Open(bde_path_spec)

        self.assertEqual(volume_system.number_of_volumes, 1)

        volume = volume_system.GetVolumeByIndex(0)
        self.assertIsNotNone(volume)

        self.assertEqual(volume.number_of_extents, 1)
        self.assertEqual(volume.number_of_attributes, 1)
        self.assertEqual(volume.identifier, "bde1")

        volume_extent = volume.extents[0]
        self.assertEqual(volume_extent.offset, 0)
        self.assertEqual(volume_extent.size, 67108864)

    def testIterateVolumesNonMatchingLocation(self):
        """Test the iterate volumes functionality with a non-matching location."""
        bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{00000000-0000-0000-0000-000000000000}",
            parent=self._os_path_spec,
        )
        volume_system = bde_volume_system.BDEVolumeSystem()

        with self.assertRaises(errors.PathSpecError):
            volume_system.Open(bde_path_spec)

        # Test with a file system of the BDE volume in the resolver context.
        resolver_context = context.Context()
        file_system = resolver.Resolver.OpenFileSystem(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_BDE, parent=self._os_path_spec
            ),
            resolver_context=resolver_context,
        )
        self.assertIsNotNone(file_system)

        with self.assertRaises(errors.PathSpecError):
            volume_system.Open(bde_path_spec, resolver_context=resolver_context)

    def testIterateVolumesNotOpened(self):
        """Test the iterate volumes functionality on a volume system not opened."""
        volume_system = bde_volume_system.BDEVolumeSystem()

        with self.assertRaises(errors.VolumeSystemError):
            _ = volume_system.number_of_volumes


if __name__ == "__main__":
    unittest.main()
