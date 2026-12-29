#!/usr/bin/env python3
"""Tests for the Overlay file entry implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import ext_attribute
from dfvfs.vfs import fake_file_system
from dfvfs.vfs import overlay_file_entry
from dfvfs.vfs import overlay_file_system
from dfvfs.vfs import xfs_attribute

from tests import test_lib as shared_test_lib


class OverlayFileEntryTestWithEXT4(shared_test_lib.BaseTestCase):
    """Tests the Overlay file entry on an ext4 image."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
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
        self._overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        self._file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self._file_system.Open()

        self._test_path_spec = self._file_system.NewOverlayPathSpec("/c.txt")

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = overlay_file_entry.OverlayFileEntry(
            self._resolver_context, self._file_system, self._test_path_spec
        )
        self.assertIsNotNone(file_entry)

        missing_spec = self._file_system.NewOverlayPathSpec("/nonexistent")
        with self.assertRaises(errors.BackEndError):
            overlay_file_entry.OverlayFileEntry(
                self._resolver_context, self._file_system, missing_spec
            )

    def testAccessTime(self):
        """Tests the access_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Tests the change_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Tests the creation_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNone(file_entry.creation_time)

    def testModificationTime(self):
        """Tests the modification_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 1)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(test_attribute, ext_attribute.EXTExtendedAttribute)
        self.assertEqual(test_attribute.name, "user.myxattr1")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"upper extended attribute")

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 25)
        self.assertEqual(stat_attribute.mode, 0o644)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 0)
        self.assertEqual(stat_attribute.size, 9)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 8396800)
        self.assertEqual(extents[0].size, 4096)

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(
            extents[0].extent_type, definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
        )

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)
        self.assertEqual(file_object.read(), b"cccccccc\n")

        self.assertIsNone(file_entry.GetFileObject(data_stream_name="ads"))

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)
        self.assertEqual(parent_file_entry.name, "testdir")
        self.assertTrue(parent_file_entry.IsDirectory())
        self.assertFalse(parent_file_entry.IsRoot())
        self.assertEqual(
            sorted(sub.name for sub in parent_file_entry.sub_file_entries),
            ["b.txt", "d.txt"],
        )

        root_file_entry = parent_file_entry.GetParentFileEntry()
        self.assertIsNotNone(root_file_entry)
        self.assertEqual(root_file_entry.name, "")
        self.assertTrue(root_file_entry.IsRoot())
        self.assertTrue(root_file_entry.IsDirectory())

        self.assertIsNone(root_file_entry.GetParentFileEntry())

    def testIsFunctions(self):
        """Tests the Is?

        functions.
        """
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        file_entry = self._file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_sub_file_entries, 5)

        expected_sub_file_entry_names = [
            "a.txt",
            "c.txt",
            "testdir",
            "newdir",
            "replacedir",
        ]

        sub_file_entry_names = [
            sub_file_entry.name for sub_file_entry in file_entry.sub_file_entries
        ]
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_data_streams, 1)
        self.assertEqual(
            [data_stream.name for data_stream in file_entry.data_streams], [""]
        )

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_data_streams, 0)
        self.assertEqual(
            [data_stream.name for data_stream in file_entry.data_streams], []
        )

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class OverlayFileEntryTestWithXFS(shared_test_lib.BaseTestCase):
    """Tests the Overlay file entry on an XFS image."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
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
        self._overlay_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

        self._file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self._file_system.Open()

        self._test_path_spec = self._file_system.NewOverlayPathSpec("/c.txt")

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = overlay_file_entry.OverlayFileEntry(
            self._resolver_context, self._file_system, self._test_path_spec
        )
        self.assertIsNotNone(file_entry)

    def testAccessTime(self):
        """Tests the access_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testChangeTime(self):
        """Tests the change_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Tests the creation_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testModificationTime(self):
        """Tests the modification_time property."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 1)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(test_attribute, xfs_attribute.XFSExtendedAttribute)
        self.assertEqual(test_attribute.name, "user.myxattr1")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"upper extended attribute")

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertEqual(stat_attribute.group_identifier, 0)
        self.assertEqual(stat_attribute.inode_number, 11088)
        self.assertEqual(stat_attribute.mode, 0o644)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 0)
        self.assertEqual(stat_attribute.size, 9)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        file_entry = self._file_system.GetFileEntryByPathSpec(self._test_path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)
        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 5656576)
        self.assertEqual(extents[0].size, 4096)

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_file_entry)
        self.assertEqual(parent_file_entry.name, "testdir")
        self.assertTrue(parent_file_entry.IsDirectory())
        self.assertFalse(parent_file_entry.IsRoot())

        root_file_entry = parent_file_entry.GetParentFileEntry()
        self.assertIsNotNone(root_file_entry)
        self.assertEqual(root_file_entry.name, "")
        self.assertTrue(root_file_entry.IsRoot())
        self.assertIsNone(root_file_entry.GetParentFileEntry())

    def testIsFunctions(self):
        """Tests the Is?

        functions.
        """
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertFalse(file_entry.IsDirectory())
        self.assertTrue(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertFalse(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        file_entry = self._file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_sub_file_entries, 5)

        expected_sub_file_entry_names = [
            "a.txt",
            "c.txt",
            "testdir",
            "newdir",
            "replacedir",
        ]

        sub_file_entry_names = [
            sub_file_entry.name for sub_file_entry in file_entry.sub_file_entries
        ]
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

    def testDataStreams(self):
        """Tests the data streams functionality."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_data_streams, 1)
        self.assertEqual(
            [data_stream.name for data_stream in file_entry.data_streams], [""]
        )

        path_spec = self._file_system.NewOverlayPathSpec("/testdir")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.number_of_data_streams, 0)
        self.assertEqual(
            [data_stream.name for data_stream in file_entry.data_streams], []
        )

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = self._file_system.NewOverlayPathSpec("/testdir/d.txt")
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)


class OverlayFileEntrySymbolicLinkTest(shared_test_lib.BaseTestCase):
    """Tests symbolic link resolution across overlay layers."""

    def setUp(self):
        """Sets up a fake-backed two-layer overlay with symbolic links."""
        self._resolver_context = context.Context()
        fake_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )
        fake_fs = fake_file_system.FakeFileSystem(
            self._resolver_context, fake_root_spec
        )
        fake_fs.Open()

        fake_fs.AddFileEntry(
            "/lower", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        fake_fs.AddFileEntry(
            "/lower/sub", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        fake_fs.AddFileEntry("/lower/target.txt", file_data=b"from lower")
        fake_fs.AddFileEntry("/lower/deleted.txt", file_data=b"gone")
        fake_fs.AddFileEntry(
            "/lower/link_abs",
            file_entry_type=definitions.FILE_ENTRY_TYPE_LINK,
            link_data="/target.txt",
        )
        fake_fs.AddFileEntry(
            "/lower/sub/link_rel",
            file_entry_type=definitions.FILE_ENTRY_TYPE_LINK,
            link_data="../upper_only.txt",
        )
        fake_fs.AddFileEntry(
            "/lower/link_deleted",
            file_entry_type=definitions.FILE_ENTRY_TYPE_LINK,
            link_data="/deleted.txt",
        )

        fake_fs.AddFileEntry(
            "/upper", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        fake_fs.AddFileEntry("/upper/target.txt", file_data=b"from upper")
        fake_fs.AddFileEntry("/upper/upper_only.txt", file_data=b"upper only")
        fake_fs.AddFileEntry(
            "/upper/deleted.txt",
            file_entry_type=definitions.FILE_ENTRY_TYPE_WHITEOUT,
        )

        self._resolver_context.CacheFileSystem(fake_root_spec, fake_fs)

        lower_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/lower"
        )
        upper_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/upper"
        )
        overlay_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=[lower_spec],
            upper_path_spec=upper_spec,
        )
        self._file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, overlay_root_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testGetLinkedFileEntry(self):
        """Tests resolving absolute, relative, and broken overlay symlinks."""
        # Symlink in lower resolves to shadowed file in upper.
        abs_link = self._file_system.GetFileEntryByPathSpec(
            self._file_system.NewOverlayPathSpec("/link_abs")
        )
        self.assertIsNotNone(abs_link)
        self.assertTrue(abs_link.IsLink())
        self.assertEqual(abs_link.link, "/target.txt")

        linked_entry = abs_link.GetLinkedFileEntry()
        self.assertIsNotNone(linked_entry)
        self.assertEqual(linked_entry.name, "target.txt")
        self.assertEqual(linked_entry.GetFileObject().read(), b"from upper")

        # Relative symlink in lower/sub resolves to file in upper root.
        rel_link = self._file_system.GetFileEntryByPathSpec(
            self._file_system.NewOverlayPathSpec("/sub/link_rel")
        )
        self.assertIsNotNone(rel_link)
        linked_entry = rel_link.GetLinkedFileEntry()
        self.assertIsNotNone(linked_entry)
        self.assertEqual(linked_entry.name, "upper_only.txt")
        self.assertEqual(linked_entry.GetFileObject().read(), b"upper only")

        # Symlink pointing to whited-out file resolves to None.
        broken_link = self._file_system.GetFileEntryByPathSpec(
            self._file_system.NewOverlayPathSpec("/link_deleted")
        )
        self.assertIsNotNone(broken_link)
        self.assertIsNone(broken_link.GetLinkedFileEntry())

        # Non-link returns None.
        regular_file = self._file_system.GetFileEntryByPathSpec(
            self._file_system.NewOverlayPathSpec("/target.txt")
        )
        self.assertIsNone(regular_file.GetLinkedFileEntry())


if __name__ == "__main__":
    unittest.main()
