#!/usr/bin/env python3
"""Tests for the Overlay File System file-like object."""

import os
import unittest

from dfvfs.file_io import overlay_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class OverlayFileWithEXT4Test(shared_test_lib.BaseTestCase):
    """Tests the Overlay file-like object implementation on an ext4 image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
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

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def _NewOverlayPathSpec(self, location):
        """Creates an overlay path specification for the test image.

        Args:
          location (str): overlay location.

        Returns:
          OverlayPathSpec: path specification.
        """
        return path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location=location,
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

    def testOpenCloseLocation(self):
        """Tests the open and close functionality using a location."""
        path_spec = self._NewOverlayPathSpec("/c.txt")

        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)
        file_object.Open()
        self.assertEqual(file_object.get_size(), 9)

        # Opening via Resolver.OpenFileObject works directly.
        resolved_file_object = resolver.Resolver.OpenFileObject(
            path_spec, resolver_context=self._resolver_context
        )
        self.assertEqual(resolved_file_object.read(), b"cccccccc\n")

    def testSeek(self):
        """Tests the seek functionality."""
        path_spec = self._NewOverlayPathSpec("/newdir/e.txt")
        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 28)

        file_object.seek(2)
        self.assertEqual(file_object.read(2), b"is")
        self.assertEqual(file_object.get_offset(), 4)

        file_object.seek(-9, os.SEEK_END)
        self.assertEqual(file_object.read(4), b"over")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"y!")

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
        """Tests the read functionality."""
        path_spec = self._NewOverlayPathSpec("/a.txt")
        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)

        file_object.Open()
        read_buffer = file_object.read()
        self.assertEqual(read_buffer, b"aaaaaaaa\n")

    def testClosedAndOpenErrors(self):
        """Tests OverlayFile error handling and closed-state operations."""
        path_spec = self._NewOverlayPathSpec("/c.txt")
        closed_file = overlay_file_io.OverlayFile(self._resolver_context, path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        path_spec.data_stream = "ads"
        with self.assertRaises(errors.NotSupported):
            overlay_file_io.OverlayFile(self._resolver_context, path_spec).Open()

        # Opening a whited-out file fails.
        whiteout_path_spec = self._NewOverlayPathSpec("/1.txt")
        with self.assertRaises(OSError):
            overlay_file_io.OverlayFile(
                self._resolver_context, whiteout_path_spec
            ).Open()

        # Opening a file hidden by an opaque directory fails.
        opaque_hidden_spec = self._NewOverlayPathSpec("/replacedir/replace.txt")
        with self.assertRaises(OSError):
            overlay_file_io.OverlayFile(
                self._resolver_context, opaque_hidden_spec
            ).Open()

        # Opening a directory fails.
        directory_path_spec = self._NewOverlayPathSpec("/testdir")
        with self.assertRaises(OSError):
            overlay_file_io.OverlayFile(
                self._resolver_context, directory_path_spec
            ).Open()


class OverlayFileWithXFSTest(shared_test_lib.BaseTestCase):
    """Tests the Overlay file-like object implementation on an XFS image."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["overlay_xfs.dd"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._lower_path_specs = [
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_XFS,
                location="/lower",
                parent=raw_path_spec,
            )
        ]
        self._upper_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_XFS,
            location="/upper",
            parent=raw_path_spec,
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def _NewOverlayPathSpec(self, location):
        """Creates an overlay path specification for the test image.

        Args:
          location (str): overlay location.

        Returns:
          OverlayPathSpec: path specification.
        """
        return path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location=location,
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

    def testOpenCloseLocation(self):
        """Tests the open and close functionality using a location."""
        path_spec = self._NewOverlayPathSpec("/c.txt")

        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)
        file_object.Open()
        self.assertEqual(file_object.get_size(), 9)

    def testSeek(self):
        """Tests the seek functionality."""
        path_spec = self._NewOverlayPathSpec("/newdir/e.txt")
        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)

        file_object.Open()
        self.assertEqual(file_object.get_size(), 28)

        file_object.seek(2)
        self.assertEqual(file_object.read(2), b"is")
        self.assertEqual(file_object.get_offset(), 4)

        file_object.seek(-9, os.SEEK_END)
        self.assertEqual(file_object.read(4), b"over")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"y!")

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
        """Tests the read functionality."""
        path_spec = self._NewOverlayPathSpec("/a.txt")
        file_object = overlay_file_io.OverlayFile(self._resolver_context, path_spec)

        file_object.Open()
        read_buffer = file_object.read()
        self.assertEqual(read_buffer, b"aaaaaaaa\n")


if __name__ == "__main__":
    unittest.main()
