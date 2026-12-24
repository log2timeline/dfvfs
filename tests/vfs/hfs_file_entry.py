#!/usr/bin/env python3
"""Tests for the file entry implementation using pyfshfs."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import hfs_attribute
from dfvfs.vfs import hfs_file_entry
from dfvfs.vfs import hfs_file_system

from tests import test_lib as shared_test_lib


class HFSFileEntryTest(shared_test_lib.BaseTestCase):
    """Tests the HFS file entry."""

    # pylint: disable=protected-access

    _IDENTIFIER_A_DIRECTORY = 18
    _IDENTIFIER_A_FILE = 19
    _IDENTIFIER_A_LINK = 22
    _IDENTIFIER_ANOTHER_FILE = 21

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["hfsplus.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._hfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS, location="/", parent=self._raw_path_spec
        )

        self._file_system = hfs_file_system.HFSFileSystem(
            self._resolver_context, self._hfs_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        file_entry = hfs_file_entry.HFSFileEntry(
            self._resolver_context, self._file_system, self._hfs_path_spec
        )

        self.assertIsNotNone(file_entry)

    def testGetAttributes(self):
        """Tests the _GetAttributes function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_FILE,
            location="/a_directory/a_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertIsNone(file_entry._attributes)

        file_entry._GetAttributes()
        self.assertIsNotNone(file_entry._attributes)
        self.assertEqual(len(file_entry._attributes), 1)

        test_attribute = file_entry._attributes[0]
        self.assertIsInstance(test_attribute, hfs_attribute.HFSExtendedAttribute)
        self.assertEqual(test_attribute.name, "myxattr")

        test_attribute_value_data = test_attribute.read()
        self.assertEqual(test_attribute_value_data, b"My extended attribute")

    def testGetDataStreams(self):
        """Tests the _GetDataStreams function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 1)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_streams = file_entry._GetDataStreams()
        self.assertEqual(len(data_streams), 2)

    def testGetStatAttribute(self):
        """Tests the _GetStatAttribute function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        stat_attribute = file_entry._GetStatAttribute()

        self.assertIsNotNone(stat_attribute)
        self.assertIsNone(stat_attribute.device_number)
        self.assertEqual(stat_attribute.group_identifier, 20)
        self.assertEqual(stat_attribute.inode_number, 21)
        self.assertEqual(stat_attribute.mode, 0o644)
        self.assertEqual(stat_attribute.number_of_links, 1)
        self.assertEqual(stat_attribute.owner_identifier, 501)
        self.assertEqual(stat_attribute.size, 22)
        self.assertEqual(stat_attribute.type, stat_attribute.TYPE_FILE)

    def testAccessTime(self):
        """Test the access_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.access_time)

    def testAddedTime(self):
        """Test the added_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.added_time)

    def testChangeTime(self):
        """Test the change_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.change_time)

    def testCreationTime(self):
        """Test the creation_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.creation_time)

    def testDataStreams(self):
        """Tests the data_streams property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 1)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [""])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 0)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, [])

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_data_streams, 2)

        data_stream_names = []
        for data_stream in file_entry.data_streams:
            data_stream_names.append(data_stream.name)

        self.assertEqual(data_stream_names, ["", "rsrc"])

    def testModificationTime(self):
        """Test the modification_time property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertIsNotNone(file_entry.modification_time)

    def testSize(self):
        """Test the size property."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.size, 22)

    def testSubFileEntries(self):
        """Tests the number_of_sub_file_entries and sub_file_entries properties."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 6)

        expected_sub_file_entry_names = [
            ".fseventsd",
            ".HFS+ Private Directory Data\r",
            "a_directory",
            "a_link",
            "passwords.txt",
            "\u2400\u2400\u2400\u2400HFS+ Private Data",
        ]

        sub_file_entry_names = []
        for sub_file_entry in file_entry.sub_file_entries:
            sub_file_entry_names.append(sub_file_entry.name)

        self.assertEqual(len(sub_file_entry_names), len(expected_sub_file_entry_names))
        self.assertEqual(
            sorted(sub_file_entry_names), sorted(expected_sub_file_entry_names)
        )

        # Test a path specification without a location.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_DIRECTORY,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertEqual(file_entry.number_of_sub_file_entries, 3)

    def testGetDataStream(self):
        """Tests the GetDataStream function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("")
        self.assertIsNotNone(data_stream)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        data_stream = file_entry.GetDataStream("rsrc")
        self.assertIsNotNone(data_stream)

    def testGetExtents(self):
        """Tests the GetExtents function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_DATA)
        self.assertEqual(extents[0].offset, 1130496)
        self.assertEqual(extents[0].size, 4096)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 0)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        extents = file_entry.GetExtents()
        self.assertEqual(len(extents), 1)

        self.assertEqual(extents[0].extent_type, definitions.EXTENT_TYPE_SYMBOLIC_LINK)
        self.assertEqual(extents[0].offset, 1134592)
        self.assertEqual(extents[0].size, 4096)

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_FILE,
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)

        self.assertIsNotNone(file_entry)

    def testGetFileObjectPathSpec(self):
        """Tests the path specification used by the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)
        original_comparable = file_entry.path_spec.comparable

        opened_path_specs = []
        original_function = resolver.Resolver.__dict__["OpenFileObject"]

        def OpenFileObject(cls, path_spec_object, resolver_context=None):
            """Records the path specification and opens the file object."""
            opened_path_specs.append(path_spec_object)
            return original_function.__func__(
                cls, path_spec_object, resolver_context=resolver_context
            )

        resolver.Resolver.OpenFileObject = classmethod(OpenFileObject)
        try:
            # The default data stream does not need a copy of the path specification.
            file_object = file_entry.GetFileObject()
            self.assertIsNotNone(file_object)
            self.assertIs(opened_path_specs[0], file_entry.path_spec)
            number_of_calls = len(opened_path_specs)

            # A named data stream is opened using a shallow copy.
            file_object = file_entry.GetFileObject(data_stream_name="rsrc")
            self.assertIsNotNone(file_object)
            self.assertIsNot(opened_path_specs[number_of_calls], file_entry.path_spec)
            self.assertIs(
                opened_path_specs[number_of_calls].parent, file_entry.path_spec.parent
            )
            self.assertEqual(opened_path_specs[number_of_calls].data_stream, "rsrc")
        finally:
            resolver.Resolver.OpenFileObject = original_function

        self.assertEqual(file_entry.path_spec.comparable, original_comparable)
        self.assertIsNone(getattr(file_entry.path_spec, "data_stream", None))

    def testGetFileObject(self):
        """Tests the GetFileObject function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 22)

        file_object = file_entry.GetFileObject(data_stream_name="bogus")
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject()
        self.assertIsNone(file_object)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        file_object = file_entry.GetFileObject(data_stream_name="rsrc")
        self.assertIsNotNone(file_object)

        self.assertEqual(file_object.get_size(), 17)

    def testGetLinkedFileEntry(self):
        """Tests the GetLinkedFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_LINK,
            location="/a_link",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        linked_file_entry = file_entry.GetLinkedFileEntry()

        self.assertIsNotNone(linked_file_entry)

        self.assertEqual(linked_file_entry.name, "another_file")

    def testGetParentFileEntry(self):
        """Tests the GetParentFileEntry function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        parent_file_entry = file_entry.GetParentFileEntry()

        self.assertIsNotNone(parent_file_entry)

        self.assertEqual(parent_file_entry.name, "a_directory")

    def testIsFunctions(self):
        """Tests the Is* functions."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            location="/a_directory/another_file",
            parent=self._raw_path_spec,
        )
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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_A_DIRECTORY,
            location="/a_directory",
            parent=self._raw_path_spec,
        )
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

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS, location="/", parent=self._raw_path_spec
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        self.assertIsNotNone(file_entry)

        self.assertTrue(file_entry.IsRoot())
        self.assertFalse(file_entry.IsVirtual())
        self.assertTrue(file_entry.IsAllocated())

        self.assertFalse(file_entry.IsDevice())
        self.assertTrue(file_entry.IsDirectory())
        self.assertFalse(file_entry.IsFile())
        self.assertFalse(file_entry.IsLink())
        self.assertFalse(file_entry.IsPipe())
        self.assertFalse(file_entry.IsSocket())

    def testEdgeCasesAndSyntheticBranches(self):
        """Tests HFSFileEntry error paths, None timestamps, sparse extents, and
        links."""
        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/missing.txt",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            hfs_file_entry.HFSFileEntry(
                self._resolver_context, self._file_system, missing_path_spec
            )

        extents_data = [(0, 4096, 0x1)]
        fake_hfs = types.SimpleNamespace(
            name="f",
            file_mode=0x81A4,
            symbolic_link_target=None,
            get_access_time_as_integer=lambda: None,
            get_added_time_as_integer=lambda: 100,
            get_entry_modification_time_as_integer=lambda: None,
            get_backup_time_as_integer=lambda: 100,
            get_creation_time_as_integer=lambda: 100,
            get_modification_time_as_integer=lambda: 100,
            number_of_extents=1,
            get_extent=extents_data.__getitem__,
        )
        valid_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            location="/passwords.txt",
            parent=self._raw_path_spec,
        )
        entry = hfs_file_entry.HFSFileEntry(
            self._resolver_context,
            self._file_system,
            valid_path_spec,
            fshfs_file_entry=fake_hfs,
        )
        self.assertIsNone(entry._GetDirectory())
        self.assertIsNone(entry.access_time)
        self.assertIsNotNone(entry.added_time)
        self.assertIsNone(entry.change_time)
        self.assertIsNone(entry.GetLinkedFileEntry())
        self.assertEqual(
            entry.GetExtents()[0].extent_type, definitions.EXTENT_TYPE_SPARSE
        )
        self.assertIsNone(entry.GetFileObject(data_stream_name="other"))

        # GetParentFileEntry on direct child of root sets parent_location to "/".
        real_entry = self._file_system.GetFileEntryByPathSpec(valid_path_spec)
        parent_entry = real_entry.GetParentFileEntry()
        self.assertIsNotNone(parent_entry)
        self.assertTrue(parent_entry.IsRoot())

        # Missing resource fork returns None instead of raising BackEndError.
        self.assertIsNone(real_entry.GetFileObject(data_stream_name="rsrc"))

        # Identifier-only path spec resolves parent via parent_identifier.
        id_only_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=self._IDENTIFIER_ANOTHER_FILE,
            parent=self._raw_path_spec,
        )
        id_only_entry = self._file_system.GetFileEntryByPathSpec(id_only_spec)
        self.assertIsNotNone(id_only_entry)
        id_parent = id_only_entry.GetParentFileEntry()
        self.assertIsNotNone(id_parent)
        self.assertEqual(id_parent.name, "a_directory")

        # Classic HFS entries with file_mode=None infer directory vs file type
        # without misclassifying empty directories (size=0) as regular files.
        for fake_mode_none, is_root, expected_type in (
            (
                types.SimpleNamespace(
                    name="",
                    file_mode=None,
                    has_resource_fork=lambda: False,
                    number_of_sub_file_entries=2,
                    size=0,
                ),
                True,
                definitions.FILE_ENTRY_TYPE_DIRECTORY,
            ),
            (
                types.SimpleNamespace(
                    name="classic_file",
                    file_mode=None,
                    has_resource_fork=lambda: False,
                    number_of_sub_file_entries=0,
                    size=128,
                ),
                False,
                definitions.FILE_ENTRY_TYPE_FILE,
            ),
            (
                types.SimpleNamespace(
                    name="rsrc_only_file",
                    file_mode=None,
                    has_resource_fork=lambda: True,
                    number_of_sub_file_entries=0,
                    size=0,
                ),
                False,
                definitions.FILE_ENTRY_TYPE_FILE,
            ),
            (
                types.SimpleNamespace(
                    name="empty_dir",
                    file_mode=None,
                    has_resource_fork=lambda: False,
                    number_of_sub_file_entries=0,
                    size=0,
                ),
                False,
                None,
            ),
            (
                types.SimpleNamespace(
                    name="classic_mode_zero_dir",
                    file_mode=0,
                    has_resource_fork=lambda: False,
                    number_of_sub_file_entries=1,
                    size=0,
                ),
                False,
                definitions.FILE_ENTRY_TYPE_DIRECTORY,
            ),
            (
                types.SimpleNamespace(
                    name="classic_mode_zero_file",
                    file_mode=0,
                    has_resource_fork=lambda: False,
                    number_of_sub_file_entries=0,
                    size=64,
                ),
                False,
                definitions.FILE_ENTRY_TYPE_FILE,
            ),
        ):
            classic_entry = hfs_file_entry.HFSFileEntry(
                self._resolver_context,
                self._file_system,
                valid_path_spec,
                fshfs_file_entry=fake_mode_none,
                is_root=is_root,
            )
            self.assertEqual(classic_entry.entry_type, expected_type)

        # Resource fork GetFileObject('rsrc') is not blocked when entry_type is
        # not FILE (consistent with _GetDataStreams and HFSFile).
        rsrc_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_HFS,
            identifier=25,
            location="/a_directory/a_resourcefork",
            parent=self._raw_path_spec,
        )
        rsrc_entry = self._file_system.GetFileEntryByPathSpec(rsrc_spec)
        rsrc_entry.entry_type = None
        self.assertIsNone(rsrc_entry.GetFileObject())
        self.assertIsNotNone(rsrc_entry.GetFileObject(data_stream_name="rsrc"))


if __name__ == "__main__":
    unittest.main()
