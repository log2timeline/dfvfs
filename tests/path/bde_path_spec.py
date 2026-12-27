#!/usr/bin/env python3
"""Tests for the BDE path specification implementation."""

import unittest

from dfvfs.path import bde_path_spec

from tests.path import test_lib


class BDEPathSpecTest(test_lib.PathSpecTestCase):
    """Tests for the BDE path specification implementation."""

    def testInitialize(self):
        """Tests the path specification initialization."""
        path_spec = bde_path_spec.BDEPathSpec(parent=self._path_spec)

        self.assertIsNotNone(path_spec)

        path_spec = bde_path_spec.BDEPathSpec(location="/bde1", parent=self._path_spec)

        self.assertIsNotNone(path_spec)

        with self.assertRaises(ValueError):
            bde_path_spec.BDEPathSpec(parent=None)

        with self.assertRaises(ValueError):
            bde_path_spec.BDEPathSpec(parent=self._path_spec, bogus="BOGUS")

    def testComparable(self):
        """Tests the path specification comparable property."""
        path_spec = bde_path_spec.BDEPathSpec(parent=self._path_spec)

        self.assertIsNotNone(path_spec)

        expected_comparable = "\n".join(["type: TEST", "type: BDE", ""])

        self.assertEqual(path_spec.comparable, expected_comparable)

        path_spec = bde_path_spec.BDEPathSpec(location="/bde1", parent=self._path_spec)

        self.assertIsNotNone(path_spec)

        expected_comparable = "\n".join(
            ["type: TEST", "type: BDE, location: /bde1", ""]
        )

        self.assertEqual(path_spec.comparable, expected_comparable)

    def testGetOwnComparableKey(self):
        """Tests the GetOwnComparableKey function."""
        path_spec = bde_path_spec.BDEPathSpec(
            parent=self._path_spec, password="bde-TEST"
        )
        self.assertEqual(path_spec.GetOwnComparableKey(), ("BDE", None))

        path_spec = bde_path_spec.BDEPathSpec(location="/bde1", parent=self._path_spec)
        self.assertEqual(path_spec.GetOwnComparableKey(), ("BDE", "/bde1"))


if __name__ == "__main__":
    unittest.main()
