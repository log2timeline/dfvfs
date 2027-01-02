#!/usr/bin/env python3
"""Tests for the file-like object implementation using pybde."""

import unittest

from dfvfs.file_io import bde_file_io
from dfvfs.file_io import tsk_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class BDEFileWithKeyChainTest(test_lib.FAT12ImageFileTestCase):
    """Tests the BitLocker Drive Encryption (BDE) file-like object.

    The credentials are passed via the key chain.
    """

    _BDE_PASSWORD = "bde-TEST"

    _IDENTIFIER_ANOTHER_FILE = 582
    _IDENTIFIER_PASSWORDS_TXT = 8

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=self._os_path_spec
        )
        resolver.Resolver.key_chain.SetCredential(
            self._bde_path_spec, "password", self._BDE_PASSWORD
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

        closed_bde = bde_file_io.BDEFile(self._resolver_context, self._bde_path_spec)
        with self.assertRaises(OSError):
            _ = closed_bde.is_locked

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestRead(file_object)


class BDEFileWithLocationTest(test_lib.FAT12ImageFileTestCase):
    """Tests the BitLocker Drive Encryption (BDE) file-like object.

    The BDE volume is referred to by a volume identifier based location.
    """

    _BDE_PASSWORD = "bde-TEST"

    _IDENTIFIER_PASSWORDS_TXT = 8

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            location="/bde{b1454b16-2fe6-4668-a9fa-ad1e84ba88db}",
            parent=self._os_path_spec,
            password=self._BDE_PASSWORD,
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has a non-matching location.
        for location in ("/bde{00000000-0000-0000-0000-000000000000}", 123):
            bde_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_BDE,
                location=location,
                parent=self._os_path_spec,
                password=self._BDE_PASSWORD,
            )
            file_object = bde_file_io.BDEFile(self._resolver_context, bde_path_spec)

            with self.subTest(location=location):
                with self.assertRaises(errors.PathSpecError):
                    file_object.Open()


class BDEFileWithPathSpecCredentialsTest(test_lib.FAT12ImageFileTestCase):
    """Tests the BitLocker Drive Encryption (BDE) file-like object.

    The credentials are passed via the path specification.
    """

    _BDE_PASSWORD = "bde-TEST"

    _IDENTIFIER_ANOTHER_FILE = 582
    _IDENTIFIER_PASSWORDS_TXT = 8

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._bde_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            parent=self._os_path_spec,
            password=self._BDE_PASSWORD,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

        closed_bde = bde_file_io.BDEFile(self._resolver_context, self._bde_path_spec)
        with self.assertRaises(OSError):
            _ = closed_bde.is_locked

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/a_directory/another_file",
            inode=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/passwords.txt",
            inode=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._bde_path_spec,
        )
        file_object = tsk_file_io.TSKFile(self._resolver_context, path_spec)

        self._TestRead(file_object)


if __name__ == "__main__":
    unittest.main()
