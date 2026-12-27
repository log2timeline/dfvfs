#!/usr/bin/env python3
"""Tests for the path specification factory."""

import inspect
import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory

from tests.path import test_lib


class FactoryTest(unittest.TestCase):
    """Class to test the path specification factory object."""

    # pylint: disable=protected-access

    def testPathSpecRegistration(self):
        """Tests the RegisterPathSpec and DeregisterPathSpec functions."""
        number_of_path_spec_types = len(factory.Factory._path_spec_types)

        factory.Factory.RegisterPathSpec(test_lib.TestPathSpec)
        self.assertEqual(
            len(factory.Factory._path_spec_types), number_of_path_spec_types + 1
        )

        with self.assertRaises(KeyError):
            factory.Factory.RegisterPathSpec(test_lib.TestPathSpec)

        factory.Factory.DeregisterPathSpec(test_lib.TestPathSpec)
        self.assertEqual(
            len(factory.Factory._path_spec_types), number_of_path_spec_types
        )

    def testNewPathSpec(self):
        """Tests the NewPathSpec function."""
        test_path_spec = factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/test"
        )

        self.assertIsNotNone(test_path_spec)

        # LUKSDE path spec is registered when dfvfs.path is imported.
        luksde_path_spec = factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE, parent=test_path_spec
        )
        self.assertIsNotNone(luksde_path_spec)

        # Multi-field volume path specs resist delimiter-injection collisions.
        for type_indicator, index_field, location_prefix in (
            (definitions.TYPE_INDICATOR_APFS_CONTAINER, "volume_index", "/apfs1"),
            (definitions.TYPE_INDICATOR_CS, "volume_index", "/cs1"),
            (definitions.TYPE_INDICATOR_LVM, "volume_index", "/lvm1"),
            (definitions.TYPE_INDICATOR_VSHADOW, "store_index", "/vss1"),
            (definitions.TYPE_INDICATOR_APM, "entry_index", "/p1"),
            (definitions.TYPE_INDICATOR_GPT, "entry_index", "/p1"),
        ):
            field_label = index_field.replace("_", " ")
            injected = factory.Factory.NewPathSpec(
                type_indicator,
                location=f"{location_prefix:s}, {field_label:s}: 1",
                parent=test_path_spec,
            )
            structured = factory.Factory.NewPathSpec(
                type_indicator,
                location=location_prefix,
                parent=test_path_spec,
                **{index_field: 1},
            )
            self.assertNotEqual(injected, structured)

    def testIsSystemLevelTypeIndicator(self):
        """Tests the IsSystemLevelTypeIndicator function."""
        result = factory.Factory.IsSystemLevelTypeIndicator(
            definitions.TYPE_INDICATOR_OS
        )
        self.assertTrue(result)

        result = factory.Factory.IsSystemLevelTypeIndicator(
            definitions.TYPE_INDICATOR_TSK
        )
        self.assertFalse(result)

    def testPropertyNamesCoverAllPathSpecs(self):
        """Tests that Factory.PROPERTY_NAMES includes all PathSpec properties."""
        ignored_parameters = frozenset(["self", "parent", "kwargs"])
        missing_properties = []
        for type_indicator, path_spec_class in factory.Factory._path_spec_types.items():
            signature = inspect.signature(path_spec_class.__init__)
            for parameter_name in signature.parameters:
                if parameter_name in ignored_parameters:
                    continue
                if parameter_name not in factory.Factory.PROPERTY_NAMES:
                    missing_properties.append((type_indicator, parameter_name))

        self.assertEqual(missing_properties, [])


if __name__ == "__main__":
    unittest.main()
