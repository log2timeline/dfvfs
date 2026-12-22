#!/usr/bin/env python3
"""Tests for the TAR extracted file-like object."""

import tarfile
import unittest

from dfvfs.file_io import tar_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class TARFileTest(test_lib.SyslogTestCase):
    """The unit test for a TAR extracted file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["tar", "syslog.tar"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/syslog", parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testEdgeCasesAndErrors(self):
        """Tests TARFile error handling and closed-state operations."""
        closed_file = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/missing",
            parent=self._tar_path_spec.parent,
        )
        with self.assertRaises(OSError):
            tar_file_io.TARFile(self._resolver_context, missing_path_spec).Open()

        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/",
            parent=self._tar_path_spec.parent,
        )
        with self.assertRaises(OSError):
            tar_file_io.TARFile(self._resolver_context, root_path_spec).Open()

        open_file = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        open_file.Open()
        try:
            open_file._current_offset = -1
            with self.assertRaises(OSError):
                open_file.read(1)
            open_file._current_offset = 0
            self.assertEqual(len(open_file.read()), open_file.get_size())

            # Truncated TAR member read raises OSError instead of tarfile.ReadError.
            def _RaiseReadError(_size=-1):
                """Simulates truncated TAR stream raising tarfile.ReadError."""
                raise tarfile.ReadError("unexpected end of data")

            open_file._current_offset = 0
            open_file._tar_ext_file.read = _RaiseReadError
            with self.assertRaises(OSError):
                open_file.read(16)
        finally:
            open_file.close()


if __name__ == "__main__":
    unittest.main()
