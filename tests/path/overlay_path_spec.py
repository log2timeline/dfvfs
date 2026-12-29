#!/usr/bin/env python3
"""Tests for the Overlay path specification implementation."""

import unittest

from dfvfs.path import fake_path_spec
from dfvfs.path import overlay_path_spec

from tests.path import test_lib


class OverlayPathSpecTest(test_lib.PathSpecTestCase):
    """Tests for the OVERLAY path specification implementation."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._lower_path_spec = fake_path_spec.FakePathSpec(location="/lower")
        self._lower2_path_spec = fake_path_spec.FakePathSpec(location="/lower2")
        self._upper_path_spec = fake_path_spec.FakePathSpec(location="/upper")

    def testInitialize(self):
        """Tests the path specification initialization."""
        path_spec = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=[self._lower_path_spec],
            upper_path_spec=self._upper_path_spec,
        )
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.location, "/test")
        self.assertEqual(path_spec.lower_path_specs, (self._lower_path_spec,))
        self.assertEqual(path_spec.upper_path_spec, self._upper_path_spec)

        # Lower-only (read-only) overlay is valid.
        lower_only = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=[self._lower_path_spec, self._lower2_path_spec],
        )
        self.assertIsNotNone(lower_only)
        self.assertIsNone(lower_only.upper_path_spec)
        self.assertEqual(
            lower_only.lower_path_specs,
            (self._lower_path_spec, self._lower2_path_spec),
        )

        # Upper-only overlay is valid.
        upper_only = overlay_path_spec.OverlayPathSpec(
            location="/test", upper_path_spec=self._upper_path_spec
        )
        self.assertIsNotNone(upper_only)
        self.assertEqual(upper_only.lower_path_specs, ())

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(
                location="/test",
                lower_path_specs=[self._lower_path_spec],
                parent=self._path_spec,
            )

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(
                location=None, lower_path_specs=[self._lower_path_spec]
            )

        with self.assertRaises(TypeError):
            overlay_path_spec.OverlayPathSpec(
                location=123, lower_path_specs=[self._lower_path_spec]
            )

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(location="/test")

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(
                location="/test",
                lower_path_specs=[self._lower_path_spec, self._lower_path_spec],
            )

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(
                location="/test",
                lower_path_specs=[self._lower_path_spec],
                upper_path_spec=self._lower_path_spec,
            )

        with self.assertRaises(TypeError):
            overlay_path_spec.OverlayPathSpec(
                location="/test", lower_path_specs=self._lower_path_spec
            )

        with self.assertRaises(TypeError):
            overlay_path_spec.OverlayPathSpec(
                location="/test", lower_path_specs=["/lower"]
            )

        with self.assertRaises(TypeError):
            overlay_path_spec.OverlayPathSpec(
                location="/test", upper_path_spec="/upper"
            )

        with self.assertRaises(ValueError):
            overlay_path_spec.OverlayPathSpec(
                location="/test",
                lower_path_specs=[self._lower_path_spec],
                bogus="BOGUS",
            )

    def testComparable(self):
        """Tests the path specification comparable property and equality."""
        path_spec = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=[self._lower_path_spec],
            upper_path_spec=self._upper_path_spec,
        )
        self.assertIsNotNone(path_spec)

        expected_comparable = (
            "type: OVERLAY, location: /test, "
            "upper: (type: FAKE, location: /upper), "
            "lower: [(type: FAKE, location: /lower)]\n"
        )
        self.assertEqual(path_spec.comparable, expected_comparable)

        same_path_spec = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=(self._lower_path_spec,),
            upper_path_spec=self._upper_path_spec,
        )
        self.assertEqual(path_spec, same_path_spec)
        self.assertEqual(hash(path_spec), hash(same_path_spec))

        different_layer_order = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=[self._lower2_path_spec, self._lower_path_spec],
        )
        other_layer_order = overlay_path_spec.OverlayPathSpec(
            location="/test",
            lower_path_specs=[self._lower_path_spec, self._lower2_path_spec],
        )
        self.assertNotEqual(different_layer_order, other_layer_order)


if __name__ == "__main__":
    unittest.main()
