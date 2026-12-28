#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyphdi."""

import types
import unittest

import pyphdi

from dfvfs.file_io import hfs_file_io
from dfvfs.file_io import phdi_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import fake_file_system

from tests.file_io import test_lib


class _FakePHDIHandle:
    """Fake pyphdi handle with a missing extent image descriptor."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the pyphdi handle interface.
    # pylint: disable=invalid-name

    extent_descriptors = [
        types.SimpleNamespace(
            image_descriptors=[types.SimpleNamespace(filename="missing.hds")]
        )
    ]

    def __init__(self):
        """Initializes a fake handle."""
        self.closed = False

    def close(self):
        """Marks the handle as closed."""
        self.closed = True

    def open_file_object(self, _file_object):
        """No-op."""


class PHDIFileTest(test_lib.HFSImageFileTestCase):
    """Tests the PHDI image file-like object."""

    _IDENTIFIER_ANOTHER_FILE = 27
    _IDENTIFIER_PASSWORDS_TXT = 26

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["hfsplus.hdd", "DiskDescriptor.xml"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._phdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_PHDI, parent=test_os_path_spec
        )
        self._gpt_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/p1", parent=self._phdi_path_spec
        )

    def testOpenCloseIdentifier(self):
        """Test the open and close functionality using an identifier."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            parent=self._gpt_path_spec,
        )
        file_object = hfs_file_io.HFSFile(self._resolver_context, path_spec)

        self._TestOpenCloseIdentifier(file_object)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            location="/passwords.txt",
            parent=self._gpt_path_spec,
        )
        file_object = hfs_file_io.HFSFile(self._resolver_context, path_spec)

        self._TestOpenCloseLocation(file_object)

        # Try open with a path specification that has no parent.
        path_spec.parent = None
        file_object = hfs_file_io.HFSFile(self._resolver_context, path_spec)

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._gpt_path_spec,
        )
        file_object = hfs_file_io.HFSFile(self._resolver_context, path_spec)

        self._TestSeek(file_object)

    def testRead(self):
        """Test the read functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_PASSWORDS_TXT,
            location="/passwords.txt",
            parent=self._gpt_path_spec,
        )
        file_object = hfs_file_io.HFSFile(self._resolver_context, path_spec)

        self._TestRead(file_object)

    def testPHDIFileErrors(self):
        """Tests PHDIFile error handling and closed-state get_size."""
        closed_file = phdi_file_io.PHDIFile(
            self._resolver_context, self._phdi_path_spec
        )
        with self.assertRaises(OSError):
            closed_file.get_size()

        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_PHDI, parent=self._phdi_path_spec.parent
        )
        test_path_spec.parent = None
        with self.assertRaises(errors.PathSpecError):
            phdi_file_io.PHDIFile(self._resolver_context, test_path_spec).Open()

        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_PHDI, parent=self._phdi_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            phdi_file_io.PHDIFile(self._resolver_context, test_path_spec).Open()

        # Missing extent data file raises OSError (and exercises nested parent copy).
        resolver_context = context.Context()
        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_file_system = fake_file_system.FakeFileSystem(
            resolver_context, root_path_spec
        )
        test_file_system.AddFileEntry("/DiskDescriptor.xml", file_data=b"xml")

        nested_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/DiskDescriptor.xml",
            parent=root_path_spec,
        )
        nested_phdi = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_PHDI, parent=nested_parent
        )
        original_handle = pyphdi.handle
        original_open_file_system = resolver.Resolver.OpenFileSystem
        original_open_file_object = resolver.Resolver.OpenFileObject
        try:
            created_handles = []

            def _NewHandle():
                handle = _FakePHDIHandle()
                created_handles.append(handle)
                return handle

            pyphdi.handle = _NewHandle
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: test_file_system
            )
            resolver.Resolver.OpenFileObject = classmethod(
                lambda _cls, _path_spec, resolver_context=None: (
                    test_file_system.GetFileObjectByPathSpec(
                        fake_path_spec.FakePathSpec(location="/DiskDescriptor.xml")
                    )
                )
            )
            with self.assertRaises(OSError):
                phdi_file_io.PHDIFile(resolver_context, nested_phdi).Open()
            self.assertTrue(created_handles[-1].closed)

            # Traversal extent filename is rejected and closes the handle.
            _FakePHDIHandle.extent_descriptors = [
                types.SimpleNamespace(
                    image_descriptors=[types.SimpleNamespace(filename="a/..\\..\\evil")]
                )
            ]
            try:
                with self.assertRaises(OSError):
                    phdi_file_io.PHDIFile(resolver_context, nested_phdi).Open()
                self.assertTrue(created_handles[-1].closed)
            finally:
                _FakePHDIHandle.extent_descriptors = [
                    types.SimpleNamespace(
                        image_descriptors=[
                            types.SimpleNamespace(filename="missing.hds")
                        ]
                    )
                ]
        finally:
            pyphdi.handle = original_handle
            resolver.Resolver.OpenFileSystem = original_open_file_system
            resolver.Resolver.OpenFileObject = original_open_file_object


if __name__ == "__main__":
    unittest.main()
