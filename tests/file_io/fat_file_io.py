#!/usr/bin/env python3
"""Tests for the File Allocation Table (FAT) file-like object."""

import unittest

from dfvfs.file_io import fat_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class FATFileTest(test_lib.FAT12ImageFileTestCase):
    """Tests the file-like object implementation using pyfsfat.file_entry."""

    # pylint: disable=protected-access

    _IDENTIFIER_ANOTHER_FILE = 0x62A0
    _IDENTIFIER_PASSWORDS_TXT = 0x1A80

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["fat12.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = fat_file_io.FATFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            location="\\passwords.txt",
            parent=self._raw_path_spec,
        )
        file_object = fat_file_io.FATFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = fat_file_io.FATFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\a_directory\\another_file",
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        file_object = fat_file_io.FATFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\passwords.txt",
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._raw_path_spec,
        )
        file_object = fat_file_io.FATFile(self._resolver_context, path_spec)

        self._TestRead(file_object)

    def testEdgeCasesAndErrors(self):
        """Tests FATFile error handling and closed-state operations."""
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\passwords.txt",
            parent=self._raw_path_spec,
        )
        closed_file = fat_file_io.FATFile(self._resolver_context, valid_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        # Missing file entry raises OSError.
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAT,
            location="\\missing.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(OSError):
            fat_file_io.FATFile(self._resolver_context, missing_path_spec).Open()

        # Data stream name raises NotSupported.
        valid_path_spec.data_stream = "ads"
        with self.assertRaises(errors.NotSupported):
            fat_file_io.FATFile(self._resolver_context, valid_path_spec).Open()
        del valid_path_spec.data_stream


if __name__ == "__main__":
    unittest.main()
