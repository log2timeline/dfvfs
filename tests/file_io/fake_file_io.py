#!/usr/bin/env python3
"""Tests for the fake file-like object implementation."""

import os
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class FakeFileTest(shared_test_lib.BaseTestCase):
    """Tests the fake file-like object."""

    # pylint: disable=protected-access

    _FILE_DATA1 = (
        b"place,user,password\n"
        b"bank,joesmith,superrich\n"
        b"alarm system,-,1234\n"
        b"treasure chest,-,1111\n"
        b"uber secret laire,admin,admin\n"
    )

    _FILE_DATA2 = b"This is another file.\n"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the Open and Close functions with a path specification."""
        test_path = "/test_data/password.txt"
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_path
        )

        file_object = fake_file_io.FakeFile(
            self._resolver_context, test_path_spec, self._FILE_DATA1
        )
        file_object.Open()

        self.assertEqual(file_object.get_size(), 116)

        # Test file without file data
        with self.assertRaises(TypeError):
            file_object = fake_file_io.FakeFile(
                self._resolver_context, test_path_spec, None
            )
            file_object.Open()

        # TODO: add a failing scenario.

    def testSeek(self):
        """Test the seek function."""
        test_path = "/test_data/another_file"
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_path
        )

        file_object = fake_file_io.FakeFile(
            self._resolver_context, test_path_spec, self._FILE_DATA2
        )
        file_object.Open()

        self.assertEqual(file_object.get_size(), 22)

        file_object.seek(10)
        self.assertEqual(file_object.read(5), b"other")
        self.assertEqual(file_object.get_offset(), 15)

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"her f")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"e.")

        # Conforming to the POSIX seek the offset can exceed the file size
        # but reading will result in no data being returned.
        file_object.seek(300, os.SEEK_SET)
        self.assertEqual(file_object.get_offset(), 300)
        self.assertEqual(file_object.read(2), b"")

        with self.assertRaises(OSError):
            file_object.seek(-10, os.SEEK_SET)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

        with self.assertRaises(OSError):
            file_object.seek(10, 5)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

    def testRead(self):
        """Test the read function."""
        test_path = "/test_data/password.txt"
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location=test_path
        )

        file_object = fake_file_io.FakeFile(
            self._resolver_context, test_path_spec, self._FILE_DATA1
        )
        file_object.Open()

        read_buffer = file_object.read()

        expected_buffer = (
            b"place,user,password\n"
            b"bank,joesmith,superrich\n"
            b"alarm system,-,1234\n"
            b"treasure chest,-,1111\n"
            b"uber secret laire,admin,admin\n"
        )

        self.assertEqual(read_buffer, expected_buffer)

        # TODO: add boundary scenarios.

    def testEdgeCasesAndErrors(self):
        """Tests FakeFile error handling and closed-state operations."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/test"
        )
        closed_file = fake_file_io.FakeFile(self._resolver_context, path_spec, b"abc")
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        with_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/test"
        )
        with_parent.parent = path_spec
        with self.assertRaises(errors.PathSpecError):
            fake_file_io.FakeFile(self._resolver_context, with_parent, b"abc").Open()

        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/test"
        )
        test_path_spec.location = None
        with self.assertRaises(errors.PathSpecError):
            fake_file_io.FakeFile(self._resolver_context, test_path_spec, b"abc").Open()

        closed_file.Open()
        try:
            closed_file._current_offset = -1
            with self.assertRaises(OSError):
                closed_file.read(1)
        finally:
            closed_file.close()


if __name__ == "__main__":
    unittest.main()
