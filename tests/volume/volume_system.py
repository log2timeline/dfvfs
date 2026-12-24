#!/usr/bin/env python3
"""Tests for the VFS volume system interface."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import fake_path_spec
from dfvfs.resolver import resolver
from dfvfs.volume import volume_system

from tests import test_lib as shared_test_lib


class _TestVolume(volume_system.Volume):
    """Volume implementation for testing."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        self._AddAttribute(volume_system.VolumeAttribute("attr1", "val1"))
        self._extents.append(volume_system.VolumeExtent(0, 512))


class _TestVolumeSystem(volume_system.VolumeSystem):
    """Volume system implementation for testing."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_FAKE

    def _Parse(self):
        """Extracts sections and volumes from the volume system."""
        self._sections.append(volume_system.VolumeExtent(0, 512))
        self._AddVolume(_TestVolume("v1"))


class VolumeSystemInterfaceTest(shared_test_lib.BaseTestCase):
    """Tests for Volume and VolumeSystem interface methods."""

    # pylint: disable=protected-access

    def testVolume(self):
        """Tests Volume methods and properties."""
        volume = _TestVolume("v1")
        self.assertEqual(len(list(volume.attributes)), 1)
        self.assertEqual(len(volume.extents), 1)
        self.assertEqual(volume.number_of_attributes, 1)
        self.assertEqual(volume.number_of_extents, 1)
        self.assertEqual(volume.GetAttribute("attr1").value, "val1")
        self.assertIsNone(volume.GetAttribute("missing"))
        self.assertFalse(volume.HasExternalData())

        # Duplicate attribute raises KeyError.
        with self.assertRaises(KeyError):
            volume._AddAttribute(volume_system.VolumeAttribute("attr1", "dup"))

        # Fresh volume calling each lazy-parse accessor directly.
        self.assertEqual(_TestVolume("v2").number_of_attributes, 1)
        self.assertEqual(_TestVolume("v3").number_of_extents, 1)
        self.assertEqual(len(_TestVolume("v4").extents), 1)
        self.assertIsNotNone(_TestVolume("v5").GetAttribute("attr1"))

    def testVolumeSystem(self):
        """Tests VolumeSystem methods, properties, and Open error paths."""
        test_volume_system = _TestVolumeSystem()
        self.assertEqual(test_volume_system.number_of_sections, 1)
        self.assertEqual(test_volume_system.number_of_volumes, 1)
        self.assertEqual(len(test_volume_system.sections), 1)
        self.assertEqual(test_volume_system.volume_identifiers, ["v1"])
        self.assertEqual(len(list(test_volume_system.volumes)), 1)

        self.assertIsNotNone(test_volume_system.GetSectionByIndex(0))
        self.assertIsNone(test_volume_system.GetSectionByIndex(-1))
        self.assertIsNone(test_volume_system.GetSectionByIndex(5))

        self.assertEqual(
            test_volume_system.GetVolumeByIdentifier("v1").identifier, "v1"
        )
        self.assertIsNone(test_volume_system.GetVolumeByIdentifier("missing"))
        self.assertEqual(test_volume_system.GetVolumeByIndex(0).identifier, "v1")
        self.assertIsNone(test_volume_system.GetVolumeByIndex(-1))
        self.assertIsNone(test_volume_system.GetVolumeByIndex(5))

        with self.assertRaises(KeyError):
            test_volume_system._AddVolume(_TestVolume("v1"))

        # Fresh volume system calling each lazy-parse accessor directly.
        self.assertEqual(_TestVolumeSystem().number_of_volumes, 1)
        self.assertEqual(len(_TestVolumeSystem().sections), 1)
        self.assertEqual(_TestVolumeSystem().volume_identifiers, ["v1"])
        self.assertEqual(len(list(_TestVolumeSystem().volumes)), 1)
        self.assertIsNotNone(_TestVolumeSystem().GetSectionByIndex(0))
        self.assertIsNotNone(_TestVolumeSystem().GetVolumeByIdentifier("v1"))
        self.assertIsNotNone(_TestVolumeSystem().GetVolumeByIndex(0))

        # Open error conditions: OpenFileSystem returns None or wrong type_indicator.
        test_path_spec = fake_path_spec.FakePathSpec(location="/")
        original_open_file_system = resolver.Resolver.OpenFileSystem
        try:
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: None
            )
            with self.assertRaises(errors.VolumeSystemError):
                test_volume_system.Open(test_path_spec)

            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    type_indicator="WRONG"
                )
            )
            with self.assertRaises(errors.VolumeSystemError):
                test_volume_system.Open(test_path_spec)
        finally:
            resolver.Resolver.OpenFileSystem = original_open_file_system


if __name__ == "__main__":
    unittest.main()
