#!/usr/bin/env python3
"""Tests for the Virtual File System (VFS) path specification interface."""

import unittest

from dfvfs.path import path_spec

from tests.path import test_lib


class TestPathSpec(path_spec.PathSpec):
    """Path specification for testing."""

    TYPE_INDICATOR = "test"

    def __init__(self, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          parent (Optional[PathSpec]): parent path specification.
        """
        super().__init__(parent=parent, **kwargs)
        self.attribute = "MyAttribute"


class NonComparablePathSpec(TestPathSpec):
    """Path specification that does not support comparison for testing."""

    # pylint: disable=redundant-returns-doc

    def GetComparableTuple(self):
        """Raises AssertionError when retrieving the comparable tuple.

        Returns:
          tuple: nested tuple representing this path specification.

        Raises:
          AssertionError: always, for testing.
        """
        raise AssertionError("GetComparableTuple should not be called.")


class PathSpecTest(test_lib.PathSpecTestCase):
    """Tests for the VFS path specification interface."""

    # pylint: disable=protected-access

    def testInitialize(self):
        """Tests the __init__ function."""
        with self.assertRaises(ValueError):
            path_spec.PathSpec()

    def testEqualAndHash(self):
        """Tests the __eq__ and __hash__ functions."""
        test_path_spec = TestPathSpec(parent=TestPathSpec())
        same_path_spec = TestPathSpec(parent=TestPathSpec())
        other_path_spec = TestPathSpec()

        self.assertEqual(test_path_spec, same_path_spec)
        self.assertEqual(hash(test_path_spec), hash(same_path_spec))
        self.assertNotEqual(test_path_spec, other_path_spec)
        self.assertNotEqual(test_path_spec, test_path_spec.comparable)

        # Comparing a path specification with itself does not need the comparable.
        test_path_spec = NonComparablePathSpec()

        self.assertEqual(test_path_spec, test_path_spec)

    def testEqualityAndHashPreventNewlineCollision(self):
        """Tests __eq__ and __hash__ reject newline-injected comparable collisions."""
        parent = TestPathSpec()
        nested = TestPathSpec(parent=parent)
        same_nested = TestPathSpec(parent=TestPathSpec())

        self.assertEqual(nested, same_nested)
        self.assertEqual(hash(nested), hash(same_nested))

        # A flat PathSpec whose comparable matches a nested PathSpec's string
        # must still compare unequal and hash distinctly.
        class _LocationPathSpec(path_spec.PathSpec):
            """Minimal location path spec for collision testing."""

            TYPE_INDICATOR = "LOC"

            def __init__(self, location, parent=None):
                super().__init__(parent=parent)
                self.location = location

            @property
            def comparable(self):
                """str: comparable representation."""
                return self._GetComparable(f"location: {self.location:s}")

        injected = _LocationPathSpec(location="/foo\ntype: LOC, location: /bar")
        real_nested = _LocationPathSpec(
            location="/bar", parent=_LocationPathSpec(location="/foo")
        )
        self.assertEqual(injected.comparable, real_nested.comparable)
        self.assertNotEqual(injected, real_nested)
        self.assertNotEqual(
            injected.GetComparableTuple(), real_nested.GetComparableTuple()
        )

        # Deep parent chains compare and hash without RecursionError.
        deep_a = TestPathSpec()
        deep_b = TestPathSpec()
        for _ in range(1100):
            deep_a = TestPathSpec(parent=deep_a)
            deep_b = TestPathSpec(parent=deep_b)
        self.assertEqual(deep_a, deep_b)
        self.assertEqual(hash(deep_a), hash(deep_b))

        # Circular parent references raise ValueError instead of looping forever.
        cyclic = TestPathSpec()
        cyclic.parent = cyclic
        with self.assertRaises(ValueError):
            _ = cyclic.comparable
        with self.assertRaises(ValueError):
            cyclic.GetComparableTuple()
        with self.assertRaises(ValueError):
            cyclic.CopyToDict()
        with self.assertRaises(ValueError):
            _ = cyclic == TestPathSpec()

    def testGetComparable(self):
        """Tests the _GetComparable function."""
        test_path_spec = TestPathSpec()

        test_comparable = test_path_spec._GetComparable()
        self.assertEqual(test_comparable, "type: test\n")

    def testComparable(self):
        """Tests the comparable property."""
        test_path_spec = TestPathSpec()

        self.assertEqual(test_path_spec.comparable, "type: test\n")

    def testTypeIndicator(self):
        """Tests the type_indicator property."""
        test_path_spec = TestPathSpec()

        self.assertEqual(test_path_spec.type_indicator, "test")

    def testCopyToDict(self):
        """Tests the CopyToDict function."""
        test_path_spec = TestPathSpec()

        test_dict = test_path_spec.CopyToDict()
        self.assertEqual(test_dict, {"attribute": "MyAttribute"})

    def testHasParent(self):
        """Tests the HasParent function."""
        test_path_spec = TestPathSpec()

        self.assertFalse(test_path_spec.HasParent())

    def testIsFileSystem(self):
        """Tests the IsFileSystem function."""
        test_path_spec = TestPathSpec()

        self.assertFalse(test_path_spec.IsFileSystem())

    def testIsSystemLevel(self):
        """Tests the IsSystemLevel function."""
        test_path_spec = TestPathSpec()

        self.assertFalse(test_path_spec.IsSystemLevel())

    def testIsVolumeSystem(self):
        """Tests the IsVolumeSystem function."""
        test_path_spec = TestPathSpec()

        self.assertFalse(test_path_spec.IsVolumeSystem())

    def testIsVolumeSystemRoot(self):
        """Tests the IsVolumeSystemRoot function."""
        test_path_spec = TestPathSpec()

        self.assertFalse(test_path_spec.IsVolumeSystemRoot())


if __name__ == "__main__":
    unittest.main()
