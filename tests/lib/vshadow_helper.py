#!/usr/bin/env python3
"""Tests for the VShadow helper functions."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import vshadow_helper
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec

from tests import test_lib as shared_test_lib


class VShadowHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the VShadow helper functions."""

    def testVShadowPathSpecGetStoreIndex(self):
        """Tests the VShadowPathSpecGetStoreIndex function."""
        parent = fake_path_spec.FakePathSpec(location="/vss.raw")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, store_index=1, parent=parent
        )
        self.assertEqual(vshadow_helper.VShadowPathSpecGetStoreIndex(path_spec), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, location="/vss2", parent=parent
        )
        self.assertEqual(vshadow_helper.VShadowPathSpecGetStoreIndex(path_spec), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, location="/vss0", parent=parent
        )
        self.assertIsNone(vshadow_helper.VShadowPathSpecGetStoreIndex(path_spec))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, store_index=-1, parent=parent
        )
        self.assertIsNone(vshadow_helper.VShadowPathSpecGetStoreIndex(path_spec))


if __name__ == "__main__":
    unittest.main()
