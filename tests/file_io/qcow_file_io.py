#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyqcow."""

import os
import tempfile
import unittest

import pyqcow

from dfvfs.file_io import qcow_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import qcow_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class _FakeQCOWFile:
    """Minimal fake pyqcow.file for testing parent chains."""

    backing_by_data = {}
    closed_instances = []

    def __init__(self):
        """Initializes a fake QCOW file."""
        self.backing_filename = None
        self.parent_file = None

    # Note: that the following functions do not follow the style guide
    # because they are part of the pyqcow file interface.
    # pylint: disable=invalid-name

    def open_file_object(self, file_object):
        """Opens the fake file object."""
        data = file_object.read()
        self.backing_filename = self.backing_by_data[data]

    def set_parent(self, parent_file):
        """Sets the parent file."""
        self.parent_file = parent_file

    def close(self):
        """Closes the fake QCOW file."""
        self.closed_instances.append(self)

    def get_media_size(self):
        """Retrieves the media size."""
        return 1024


class QCOWFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the QCOW image file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.qcow2"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._qcow_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._qcow_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._qcow_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._qcow_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._qcow_path_spec)

    def testGetSizeNotOpenedAndParentFiles(self):
        """Tests get_size when closed and _OpenParentFile with backing chains."""
        resolver_context = context.Context()
        closed_file = qcow_file_io.QCOWFile(resolver_context, self._qcow_path_spec)
        with self.assertRaises(OSError):
            closed_file.get_size()

        # Build a temporary directory with a 2-level backing chain and a missing parent.
        _FakeQCOWFile.backing_by_data = {
            b"child": "middle.qcow2",
            b"middle": "base.qcow2",
            b"base": None,
            b"orphan": "missing.qcow2",
        }
        _FakeQCOWFile.closed_instances = []

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            for filename, content in (
                ("child.qcow2", b"child"),
                ("middle.qcow2", b"middle"),
                ("base.qcow2", b"base"),
                ("orphan.qcow2", b"orphan"),
            ):
                with open(os.path.join(temp_directory, filename), "wb") as file_object:
                    file_object.write(content)

            child_os_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location=os.path.join(temp_directory, "child.qcow2"),
            )
            orphan_os_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location=os.path.join(temp_directory, "orphan.qcow2"),
            )
            child_path_spec = qcow_path_spec.QCOWPathSpec(parent=child_os_path_spec)
            orphan_path_spec = qcow_path_spec.QCOWPathSpec(parent=orphan_os_path_spec)
            test_path_spec = qcow_path_spec.QCOWPathSpec(
                parent=qcow_path_spec.QCOWPathSpec(parent=child_os_path_spec)
            )

            original_pyqcow_file = pyqcow.file
            pyqcow.file = _FakeQCOWFile
            try:
                qcow_file = qcow_file_io.QCOWFile(resolver_context, child_path_spec)
                qcow_file.Open()
                self.assertEqual(qcow_file.get_size(), 1024)
                # Two parent files opened: middle.qcow2 and base.qcow2.
                self.assertEqual(len(qcow_file._parent_qcow_files), 2)
                qcow_file._Close()
                qcow_file._is_open = False
                # Main + 2 parents closed.
                self.assertEqual(len(_FakeQCOWFile.closed_instances), 3)

                # Missing backing file returns silently without error.
                orphan_file = qcow_file_io.QCOWFile(resolver_context, orphan_path_spec)
                orphan_file.Open()
                self.assertEqual(len(orphan_file._parent_qcow_files), 0)
                orphan_file._Close()
                orphan_file._is_open = False

                # Parent path spec without location raises PathSpecError.
                fake_qcow = _FakeQCOWFile()
                fake_qcow.backing_filename = "base.qcow2"
                file_system = resolver.Resolver.OpenFileSystem(
                    child_os_path_spec, resolver_context=resolver_context
                )
                with self.assertRaises(errors.PathSpecError):
                    qcow_file._OpenParentFile(
                        file_system, test_path_spec.parent, fake_qcow
                    )
            finally:
                pyqcow.file = original_pyqcow_file
                _FakeQCOWFile.backing_by_data = {}
                _FakeQCOWFile.closed_instances = []
                resolver_context.Empty()

    def testBackingFilenameSecurityCyclesAndCleanup(self):
        """Tests QCOW backing filename sanitization, cycles, depth, and cleanup."""
        resolver_context = context.Context()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            outside_path = os.path.join(temp_directory, "outside.qcow2")
            nested_dir = os.path.join(temp_directory, "images")
            os.makedirs(nested_dir)

            with open(outside_path, "wb") as file_object:
                file_object.write(b"outside")

            files = {
                "traversal.qcow2": b"traversal",
                "dotdot.qcow2": b"dotdot",
                "self.qcow2": b"self",
                "cycle_a.qcow2": b"cycle_a",
                "cycle_b.qcow2": b"cycle_b",
            }
            for index in range(35):
                files[f"deep_{index:02d}.qcow2"] = f"deep_{index:02d}".encode("ascii")

            for filename, content in files.items():
                with open(os.path.join(nested_dir, filename), "wb") as file_object:
                    file_object.write(content)

            backing_by_data = {
                b"outside": None,
                b"traversal": "../outside.qcow2",
                b"dotdot": "../../..",
                b"self": "self.qcow2",
                b"cycle_a": "cycle_b.qcow2",
                b"cycle_b": "cycle_a.qcow2",
            }
            for index in range(34):
                backing_by_data[f"deep_{index:02d}".encode("ascii")] = (
                    f"deep_{index + 1:02d}.qcow2"
                )
            backing_by_data[b"deep_34"] = None

            _FakeQCOWFile.backing_by_data = backing_by_data
            _FakeQCOWFile.closed_instances = []

            original_pyqcow_file = pyqcow.file
            pyqcow.file = _FakeQCOWFile
            try:
                # Traversal hint looks only next to the image, never outside.
                traversal_spec = qcow_path_spec.QCOWPathSpec(
                    parent=path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_OS,
                        location=os.path.join(nested_dir, "traversal.qcow2"),
                    )
                )
                traversal_file = qcow_file_io.QCOWFile(resolver_context, traversal_spec)
                traversal_file.Open()
                self.assertEqual(len(traversal_file._parent_qcow_files), 0)
                traversal_file._Close()
                traversal_file._is_open = False

                # Rejected backing names, self-cycle, 2-file cycle, and >32 depth
                # all raise OSError and close every opened handle.
                for filename, expected_closes in (
                    ("dotdot.qcow2", 1),
                    ("self.qcow2", 1),
                    ("cycle_a.qcow2", 2),
                    ("deep_00.qcow2", 33),
                ):
                    _FakeQCOWFile.closed_instances = []
                    bad_spec = qcow_path_spec.QCOWPathSpec(
                        parent=path_spec_factory.Factory.NewPathSpec(
                            definitions.TYPE_INDICATOR_OS,
                            location=os.path.join(nested_dir, filename),
                        )
                    )
                    bad_file = qcow_file_io.QCOWFile(resolver_context, bad_spec)
                    with self.assertRaises(OSError):
                        bad_file.Open()
                    self.assertEqual(
                        len(_FakeQCOWFile.closed_instances), expected_closes
                    )
                    self.assertEqual(len(bad_file._parent_qcow_files), 0)
            finally:
                pyqcow.file = original_pyqcow_file
                _FakeQCOWFile.backing_by_data = {}
                _FakeQCOWFile.closed_instances = []
                resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
