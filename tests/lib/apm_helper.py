#!/usr/bin/env python3
"""Tests for the APM helper functions."""

import unittest

from dfvfs.lib import apm_helper
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec

from tests import test_lib as shared_test_lib


class APMHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the APM helper functions."""

    def testAPMPathSpecGetEntryIndex(self):
        """Tests the APMPathSpecGetEntryIndex function."""
        parent = fake_path_spec.FakePathSpec(location="/apm.dmg")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=2, parent=parent
        )
        self.assertEqual(apm_helper.APMPathSpecGetEntryIndex(path_spec), 2)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/p3", parent=parent
        )
        self.assertEqual(apm_helper.APMPathSpecGetEntryIndex(path_spec), 2)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/", parent=parent
        )
        self.assertIsNone(apm_helper.APMPathSpecGetEntryIndex(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=-1, parent=parent
        )
        self.assertIsNone(apm_helper.APMPathSpecGetEntryIndex(path_spec))


if __name__ == "__main__":
    unittest.main()
