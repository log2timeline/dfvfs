#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyluksde."""

import unittest

from dfvfs.file_io import luksde_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class LUKSDEFileWithKeyChainTest(test_lib.Ext2ImageFileTestCase):
    """Tests the LUKS Drive Encryption file-like object.

    The credentials are passed via the key chain.
    """

    _LUKSDE_PASSWORD = "luksde-TEST"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["luks1.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._luksde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE, parent=self._os_path_spec
        )

        resolver.Resolver.key_chain.SetCredential(
            self._luksde_path_spec, "password", self._LUKSDE_PASSWORD
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._luksde_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._luksde_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

        closed_luks = luksde_file_io.LUKSDEFile(
            self._resolver_context, self._luksde_path_spec
        )
        with self.assertRaises(OSError):
            _ = closed_luks.is_locked

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._luksde_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._luksde_path_spec)


class LUKSDEFileWithPathSpecCredentialsTest(test_lib.Ext2ImageFileTestCase):
    """Tests the LUKS Drive Encryption file-like object.

    The credentials are passed via the path specification.
    """

    _LUKSDE_PASSWORD = "luksde-TEST"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["luks1.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._luksde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE,
            parent=self._os_path_spec,
            password=self._LUKSDE_PASSWORD,
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._luksde_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._luksde_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE,
            parent=self._os_path_spec,
            password=self._LUKSDE_PASSWORD,
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

        closed_luks = luksde_file_io.LUKSDEFile(
            self._resolver_context, self._luksde_path_spec
        )
        with self.assertRaises(OSError):
            _ = closed_luks.is_locked

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._luksde_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._luksde_path_spec)


if __name__ == "__main__":
    unittest.main()
