#!/usr/bin/env python3
"""Tests for the Keramics path specification implementation."""

import unittest

from dfvfs.path import keramics_path_spec

from tests.path import test_lib


class KeramicsPathSpecTest(test_lib.PathSpecTestCase):
    """Tests for the Keramics path specification implementation."""

    def testInitialize(self):
        """Tests the path specification initialization."""
        path_spec = keramics_path_spec.KeramicsPathSpec(location="/test", parent=None)

        self.assertIsNotNone(path_spec)
        self.assertTrue(path_spec.IsFileSystem())

        with self.assertRaises(ValueError):
            keramics_path_spec.KeramicsPathSpec(parent=None)

        with self.assertRaises(ValueError):
            keramics_path_spec.KeramicsPathSpec(bogus="BOGUS", parent=None)

    def testComparable(self):
        """Tests the path specification comparable property."""
        path_spec = keramics_path_spec.KeramicsPathSpec(location="/test", parent=None)

        self.assertIsNotNone(path_spec)
        self.assertTrue(path_spec.IsFileSystem())

        expected_comparable = "\n".join(["type: KERAMICS, location: /test", ""])

        self.assertEqual(path_spec.comparable, expected_comparable)

        # Empty data_stream normalizes to None in GetOwnComparableKey.
        empty_stream_spec = keramics_path_spec.KeramicsPathSpec(
            data_stream="", location="/test", parent=None
        )
        self.assertEqual(path_spec, empty_stream_spec)
        self.assertEqual(hash(path_spec), hash(empty_stream_spec))


if __name__ == "__main__":
    unittest.main()
