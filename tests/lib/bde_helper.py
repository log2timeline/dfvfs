#!/usr/bin/env python3
"""Tests for the helper functions for BitLocker Drive Encryption (BDE) support."""

import unittest

import pybde

from dfvfs.lib import bde_helper
from dfvfs.path import bde_path_spec
from dfvfs.path import fake_path_spec

from tests import test_lib as shared_test_lib


class BDEHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the helper functions for BitLocker Drive Encryption (BDE) support."""

    def testBDEVolumeMatchesPathSpec(self):
        """Tests the BDEVolumeMatchesPathSpec function."""
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")

        bde_volume = pybde.volume()
        bde_volume.open(test_path)

        try:
            path_spec = bde_path_spec.BDEPathSpec(parent=test_fake_path_spec)
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertTrue(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde1", parent=test_fake_path_spec
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertTrue(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}",
                parent=test_fake_path_spec,
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertTrue(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde{00000000-0000-0000-0000-000000000000}",
                parent=test_fake_path_spec,
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertFalse(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde2", parent=test_fake_path_spec
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertFalse(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde", parent=test_fake_path_spec
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertFalse(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/bde{}", parent=test_fake_path_spec
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertFalse(result)

            path_spec = bde_path_spec.BDEPathSpec(
                location="/", parent=test_fake_path_spec
            )
            result = bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec)
            self.assertFalse(result)

        finally:
            bde_volume.close()


if __name__ == "__main__":
    unittest.main()
