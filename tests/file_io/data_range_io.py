#!/usr/bin/env python3
"""Tests for the data range file-like object."""

import os
import unittest

from dfvfs.file_io import data_range_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class DataRangeTest(test_lib.SyslogTestCase):
    """Tests for the data range file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._data_range_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=test_os_path_spec,
            range_offset=167,
            range_size=1080,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = data_range_io.DataRange(
            self._resolver_context, self._data_range_path_spec
        )
        file_object.Open()

        self.assertEqual(file_object.get_size(), 1080)

    def testSetRange(self):
        """Test the _SetRange function."""
        file_object = data_range_io.DataRange(
            self._resolver_context, self._data_range_path_spec
        )

        self.assertEqual(file_object._range_offset, -1)
        self.assertEqual(file_object._range_size, -1)

        file_object._SetRange(167, 1080)

        self.assertEqual(file_object._range_offset, 167)
        self.assertEqual(file_object._range_size, 1080)

        with self.assertRaises(ValueError):
            file_object._SetRange(-1, 1080)

        with self.assertRaises(ValueError):
            file_object._SetRange(167, -1)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = data_range_io.DataRange(
            self._resolver_context, self._data_range_path_spec
        )
        file_object.Open()

        self.assertEqual(file_object.get_size(), 1080)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = data_range_io.DataRange(
            self._resolver_context, self._data_range_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object, base_offset=0)

    def testRead(self):
        """Test the read functionality."""
        file_object = data_range_io.DataRange(
            self._resolver_context, self._data_range_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object, base_offset=0)

    def testReadNegativeSize(self):
        """Test reading with a negative size stays within the data range."""
        test_path = self._GetTestFilePath(["syslog"])
        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=test_os_path_spec,
            range_offset=167,
            range_size=4,
        )
        file_object = data_range_io.DataRange(self._resolver_context, path_spec)
        file_object.Open()

        data = file_object.read(-1)
        self.assertEqual(len(data), 4)
        self.assertEqual(file_object.get_offset(), 4)

        file_object.seek(1, os.SEEK_SET)
        data = file_object.read(-1)
        self.assertEqual(len(data), 3)
        self.assertEqual(file_object.get_offset(), 4)

    def testEdgeCasesAndErrors(self):
        """Tests DataRange error handling and closed-state operations."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=os_path_spec,
            range_offset=1,
            range_size=10,
        )

        # Missing parent raises PathSpecError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=os_path_spec,
            range_offset=1,
            range_size=10,
        )
        test_path_spec.parent = None
        with self.assertRaises(errors.PathSpecError):
            data_range_io.DataRange(self._resolver_context, test_path_spec).Open()

        # Missing range_offset/range_size raises PathSpecError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=os_path_spec,
            range_offset=1,
            range_size=10,
        )
        test_path_spec.range_offset = None
        with self.assertRaises(errors.PathSpecError):
            data_range_io.DataRange(self._resolver_context, test_path_spec).Open()

        closed_file = data_range_io.DataRange(self._resolver_context, valid_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        closed_file.Open()
        try:
            closed_file._current_offset = -1
            with self.assertRaises(OSError):
                closed_file.read(1)
            with self.assertRaises(OSError):
                closed_file.seek(0)
            closed_file._current_offset = 0
            closed_file._range_size = -1
            with self.assertRaises(OSError):
                closed_file.read(1)
        finally:
            closed_file.close()

        # Huge (>= 2^63) range_offset and range_size clamp against parent size
        # instead of raising OverflowError in seek/read.
        huge_offset_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=os_path_spec,
            range_offset=1 << 63,
            range_size=10,
        )
        huge_offset_file = data_range_io.DataRange(
            self._resolver_context, huge_offset_spec
        )
        huge_offset_file.Open()
        try:
            self.assertEqual(huge_offset_file.read(1), b"")
        finally:
            huge_offset_file.close()

        huge_size_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=os_path_spec,
            range_offset=0,
            range_size=1 << 63,
        )
        huge_size_file = data_range_io.DataRange(self._resolver_context, huge_size_spec)
        huge_size_file.Open()
        try:
            self.assertEqual(len(huge_size_file.read()), 116)
        finally:
            huge_size_file.close()


if __name__ == "__main__":
    unittest.main()
