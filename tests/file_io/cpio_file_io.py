#!/usr/bin/env python3
"""Tests for the CPIO extracted file-like object."""

import unittest

from dfvfs.file_io import cpio_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class CPIOBinaryFileTest(test_lib.SyslogTestCase):
    """The unit test for a CPIO extracted file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.bin.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testClosedAndMissingEntryErrors(self):
        """Tests CPIOFile error handling and closed-state operations."""
        closed_file = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/missing",
            parent=self._cpio_path_spec.parent,
        )
        with self.assertRaises(OSError):
            cpio_file_io.CPIOFile(self._resolver_context, missing_path_spec).Open()

        # Opening a non-regular entry (root directory) raises OSError.
        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/",
            parent=self._cpio_path_spec.parent,
        )
        with self.assertRaises(OSError):
            cpio_file_io.CPIOFile(self._resolver_context, root_path_spec).Open()

        # Default read() and read(-1) return all remaining bytes.
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()
        data_all = file_object.read()
        self.assertEqual(len(data_all), 1247)
        file_object.seek(10)
        self.assertEqual(file_object.read(0), b"")
        self.assertEqual(file_object.read(-1), data_all[10:])


class CPIOPortableASCIIFileTest(test_lib.SyslogTestCase):
    """The unit test for a CPIO extracted file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.odc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)


class CPIONewASCIIFileTest(test_lib.SyslogTestCase):
    """The unit test for a CPIO extracted file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.newc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)


class CPIONewASCIIFileWithChecksumTest(test_lib.SyslogTestCase):
    """The unit test for a CPIO extracted file-like object."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.crc.cpio"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._cpio_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CPIO,
            location="/syslog",
            parent=test_os_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = cpio_file_io.CPIOFile(
            self._resolver_context, self._cpio_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)


if __name__ == "__main__":
    unittest.main()
