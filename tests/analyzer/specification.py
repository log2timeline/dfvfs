#!/usr/bin/env python3
"""Tests for the format specification classes."""

import unittest

from dfvfs.analyzer import specification

from tests import test_lib as shared_test_lib


class FormatSpecificationStoreTest(shared_test_lib.BaseTestCase):
    """Class to test the specification store."""

    # pylint: disable=protected-access

    def testAddSpecification(self):
        """Function to test the AddSpecification function."""
        store = specification.FormatSpecificationStore()

        format_regf = specification.FormatSpecification("REGF")
        format_regf.AddNewSignature(b"regf", offset=0)

        format_esedb = specification.FormatSpecification("ESEDB")
        format_esedb.AddNewSignature(b"\xef\xcd\xab\x89", offset=4)

        store.AddSpecification(format_regf)
        store.AddSpecification(format_esedb)

        with self.assertRaises(KeyError):
            store.AddSpecification(format_regf)

        new_specification = store.AddNewSpecification("NEW")
        self.assertEqual(new_specification.identifier, "NEW")
        with self.assertRaises(KeyError):
            store.AddNewSpecification("NEW")

        # Duplicate signature identifier in _signature_map raises KeyError.
        duplicate_store = specification.FormatSpecificationStore()
        duplicate_store._signature_map["DUP:1"] = format_regf
        duplicate_specification = specification.FormatSpecification("DUP")
        duplicate_specification.AddNewSignature(b"dup", offset=0)
        with self.assertRaises(KeyError):
            duplicate_store.AddSpecification(duplicate_specification)

        # Adding the same FormatSpecification to two stores does not cross-mutate
        # signature identifiers in the first store.
        shared_spec = specification.FormatSpecification("SHARED")
        shared_spec.AddNewSignature(b"abc", offset=0)

        store_a = specification.FormatSpecificationStore()
        store_b = specification.FormatSpecificationStore()
        store_b.AddNewSpecification("OTHER").AddNewSignature(b"xyz", offset=0)

        store_a.AddSpecification(shared_spec)
        store_b.AddSpecification(shared_spec)

        spec_a = next(store_a.specifications)
        spec_b = next(
            spec for spec in store_b.specifications if spec.identifier == "SHARED"
        )
        self.assertEqual(spec_a.signatures[0].identifier, "SHARED:0")
        self.assertEqual(spec_b.signatures[0].identifier, "SHARED:1")
        self.assertIs(store_a.GetSpecificationBySignature("SHARED:0"), spec_a)
        self.assertIs(store_b.GetSpecificationBySignature("SHARED:1"), spec_b)
        self.assertIsNone(shared_spec.signatures[0].identifier)


if __name__ == "__main__":
    unittest.main()
