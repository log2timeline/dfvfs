#!/usr/bin/env python3
"""Tests for the file-like object implementation using pyvhdi."""

import unittest

import pyvhdi

from dfvfs.file_io import vhdi_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import fake_file_system

from tests.file_io import test_lib


class _FakeVHDIFile:
    """Fake pyvhdi file."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the pyvhdi file interface.
    # pylint: disable=invalid-name

    def __init__(self):
        self.parent_filename = None
        self.parent_identifier = None

    def open_file_object(self, file_object):
        """Configures parent chain based on content."""
        data = file_object.read()
        if data == b"mid":
            self.parent_identifier = "base-id"
            self.parent_filename = "base.vhd"

    def set_parent(self, _parent):
        """No-op."""

    def close(self):
        """No-op."""


class Version1DynamicVHDIFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the VHDI file-like object on a dynamic VHD image file."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._vhdi_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._vhdi_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._vhdi_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._vhdi_path_spec)


class Version1DifferentialVHDIFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the VHDI file-like object on a differential VHD image file."""

    _INODE_ANOTHER_FILE = 16
    _INODE_PASSWORDS_TXT = 15

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["image-differential.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._vhdi_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._vhdi_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._vhdi_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._vhdi_path_spec)


class Version2VHDIFileTest(test_lib.Ext2ImageFileTestCase):
    """Tests the VHDI file-like object on a VHDX image file."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        test_path = self._GetTestFilePath(["ext2.vhdx"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._vhdi_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._vhdi_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._vhdi_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._vhdi_path_spec)


class WindowsVersion1DifferentialVHDIFileTestFAT(test_lib.WindowsFATImageFileTestCase):
    """Tests the VHDI file-like object on a differential VHD image file."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["fat-differential.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion1DifferentialVHDIFileTestNTFS(
    test_lib.WindowsNTFSImageFileTestCase
):
    """Tests the VHDI file-like object on a differential VHD image file."""

    _MFT_ENTRY_ANOTHER_FILE = 37
    _MFT_ENTRY_PASSWORDS_TXT = 36

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-differential.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion1DynamicVHDIFileTest(test_lib.WindowsNTFSImageFileTestCase):
    """Tests the VHDI file-like object on a dynamic VHD image file."""

    _MFT_ENTRY_ANOTHER_FILE = 36
    _MFT_ENTRY_PASSWORDS_TXT = 35

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-dynamic.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion1FixedVHDIFileTest(test_lib.WindowsNTFSImageFileTestCase):
    """Tests the VHDI file-like object on a fixed VHD image file."""

    _MFT_ENTRY_ANOTHER_FILE = 36
    _MFT_ENTRY_PASSWORDS_TXT = 35

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-fixed.vhd"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion2DifferentialVHDIFileTestFAT(test_lib.WindowsFATImageFileTestCase):
    """Tests the VHDI file-like object on a differential VHDX image file."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["fat-differential.vhdx"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseInode(self):
        """Test the open and close functionality using an inode."""
        self._TestOpenCloseInode(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

        # Try open with a path specification that has no parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )
        path_spec.parent = None

        with self.assertRaises(errors.PathSpecError):
            self._TestOpenCloseLocation(path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion2DifferentialVHDIFileTestNTFS(
    test_lib.WindowsNTFSImageFileTestCase
):
    """Tests the VHDI file-like object on a differential VHDX image file."""

    _MFT_ENTRY_ANOTHER_FILE = 36
    _MFT_ENTRY_PASSWORDS_TXT = 35

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-differential.vhdx"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion2DynamicVHDIFileTest(test_lib.WindowsNTFSImageFileTestCase):
    """Tests the VHDI file-like object on a dynamic VHDX image file."""

    _MFT_ENTRY_ANOTHER_FILE = 36
    _MFT_ENTRY_PASSWORDS_TXT = 35

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-dynamic.vhdx"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)


class WindowsVersion2FixedVHDIFileTest(test_lib.WindowsNTFSImageFileTestCase):
    """Tests the VHDI file-like object on a fixed VHDX image file."""

    # pylint: disable=protected-access

    _MFT_ENTRY_ANOTHER_FILE = 36
    _MFT_ENTRY_PASSWORDS_TXT = 35

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()

        test_path = self._GetTestFilePath(["ntfs-fixed.vhdx"])
        self._SkipIfPathNotExists(test_path)

        self._os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._vhdi_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VHDI, parent=self._os_path_spec
        )
        self._partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            parent=self._vhdi_path_spec,
        )

    def testOpenCloseMFTEntry(self):
        """Test the open and close functionality using a MFT entry."""
        self._TestOpenCloseMFTEntry(self._partition_path_spec)

    def testOpenCloseLocation(self):
        """Test the open and close functionality using a location."""
        self._TestOpenCloseLocation(self._partition_path_spec)

    def testSeek(self):
        """Test the seek functionality."""
        self._TestSeek(self._partition_path_spec)

    def testRead(self):
        """Test the read functionality."""
        self._TestRead(self._partition_path_spec)

    def testVHDIFileErrorsAndParentChain(self):
        """Tests VHDIFile closed get_size and _OpenParentFile edge cases."""
        resolver_context = context.Context()
        closed_file = vhdi_file_io.VHDIFile(resolver_context, self._vhdi_path_spec)
        with self.assertRaises(OSError):
            closed_file.get_size()

        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_file_system = fake_file_system.FakeFileSystem(
            resolver_context, root_path_spec
        )
        test_file_system.AddFileEntry("/child.vhd", file_data=b"child")
        test_file_system.AddFileEntry("/mid.vhd", file_data=b"mid")
        test_file_system.AddFileEntry("/base.vhd", file_data=b"base")

        # Parent path spec without location raises PathSpecError.
        with self.assertRaises(errors.PathSpecError):
            closed_file._OpenParentFile(test_file_system, self._vhdi_path_spec, None)

        # Missing parent file returns cleanly; 2-level parent chain recurses.
        nested_child = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/child.vhd", parent=root_path_spec
        )
        missing_parent_vhdi = _FakeVHDIFile()
        missing_parent_vhdi.parent_filename = "missing.vhd"
        closed_file._OpenParentFile(test_file_system, nested_child, missing_parent_vhdi)

        chain_vhdi = _FakeVHDIFile()
        chain_vhdi.parent_filename = "mid.vhd"
        original_pyvhdi_file = pyvhdi.file
        original_open_file_object = resolver.Resolver.OpenFileObject
        try:
            pyvhdi.file = _FakeVHDIFile
            resolver.Resolver.OpenFileObject = classmethod(
                lambda _cls, path_spec, resolver_context=None: (
                    test_file_system.GetFileObjectByPathSpec(
                        fake_path_spec.FakePathSpec(location=path_spec.location)
                    )
                )
            )
            closed_file._OpenParentFile(
                test_file_system,
                fake_path_spec.FakePathSpec(location="/child.vhd"),
                chain_vhdi,
            )
            self.assertEqual(len(closed_file._parent_vhdi_files), 2)

            # Verify 3-level chain closes child -> mid -> base in order.
            close_order = []

            class _TrackingVHDI:
                """VHDI handle that records its close order."""

                # pylint: disable=invalid-name

                def __init__(self, label):
                    self._label = label

                def close(self):
                    """Records close."""
                    close_order.append(self._label)

            closed_file._file_object = _TrackingVHDI("child")
            closed_file._parent_vhdi_files = [
                _TrackingVHDI("mid"),
                _TrackingVHDI("base"),
            ]
            closed_file._Close()
            self.assertEqual(close_order, ["child", "mid", "base"])

            # Traversal parent_filename and direct cycle are rejected.
            traversal_vhdi = _FakeVHDIFile()
            traversal_vhdi.parent_filename = "a/..\\.."
            with self.assertRaises(OSError):
                closed_file._OpenParentFile(
                    test_file_system,
                    fake_path_spec.FakePathSpec(location="/child.vhd"),
                    traversal_vhdi,
                )

            cycle_vhdi = _FakeVHDIFile()
            cycle_vhdi.parent_filename = "child.vhd"
            with self.assertRaises(OSError):
                closed_file._OpenParentFile(
                    test_file_system,
                    fake_path_spec.FakePathSpec(location="/child.vhd"),
                    cycle_vhdi,
                )
        finally:
            pyvhdi.file = original_pyvhdi_file
            resolver.Resolver.OpenFileObject = original_open_file_object


if __name__ == "__main__":
    unittest.main()
