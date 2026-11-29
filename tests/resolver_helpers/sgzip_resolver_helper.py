#!/usr/bin/env python3
"""Tests for the SGZIP image resolver helper implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver_helpers import sgzip_resolver_helper

from tests.resolver_helpers import test_lib


class SGZIPResolverHelperTest(test_lib.ResolverHelperTestCase):
    """Tests for the SGZIP image resolver helper implementation."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ext2.sgz"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._sgzip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SGZIP, parent=test_os_path_spec
        )

    def testNewFileObject(self):
        """Tests the NewFileObject function."""
        resolver_helper_object = sgzip_resolver_helper.SGZIPResolverHelper()
        self._TestNewFileObject(resolver_helper_object, self._sgzip_path_spec)

    def testNewFileSystem(self):
        """Tests the NewFileSystem function."""
        resolver_helper_object = sgzip_resolver_helper.SGZIPResolverHelper()
        self._TestNewFileSystemRaisesNotSupported(
            resolver_helper_object, self._sgzip_path_spec
        )


if __name__ == "__main__":
    unittest.main()
