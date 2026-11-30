#!/usr/bin/env python3
"""Tests for the Seekable GZIP (SGZIP) image file-like object implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory

from tests.file_io import test_lib


class SGZIPFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the SGZIP image file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.sgz"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._sgzip_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SGZIP, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._sgzip_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._sgzip_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_SGZIP, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._sgzip_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._sgzip_path_spec)


if __name__ == "__main__":
    unittest.main()
