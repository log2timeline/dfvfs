#!/usr/bin/env python3
"""Tests for the Overlay resolver helper implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver_helpers import overlay_resolver_helper

from tests.resolver_helpers import test_lib


class OverlayResolverHelperTest(test_lib.ResolverHelperTestCase):
    """Tests for the Overlay resolver helper implementation."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["overlay_ext4.dd"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._lower_path_specs = [
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_EXT,
                location="/lower",
                parent=raw_path_spec,
            )
        ]
        self._upper_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/upper",
            parent=raw_path_spec,
        )

    def testNewFileObject(self):
        """Tests the NewFileObject function."""
        test_overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/c.txt",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        resolver_helper_object = overlay_resolver_helper.OverlayResolverHelper()
        self._TestNewFileObject(resolver_helper_object, test_overlay_path_spec)

    def testNewFileSystem(self):
        """Tests the NewFileSystem function."""
        test_overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        resolver_helper_object = overlay_resolver_helper.OverlayResolverHelper()
        self._TestNewFileSystem(resolver_helper_object, test_overlay_path_spec)


if __name__ == "__main__":
    unittest.main()
