#!/usr/bin/env python3
"""Tests for the file system searcher."""

import os
import re
import types
import unittest

from dfvfs.helpers import fake_file_system_builder
from dfvfs.helpers import file_system_searcher
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.path import os_path_spec
from dfvfs.path import raw_path_spec
from dfvfs.path import tsk_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_entry
from dfvfs.vfs import os_file_system
from dfvfs.vfs import tsk_file_system

from tests import test_lib as shared_test_lib


class CountingString(str):
    """String that counts lower calls."""

    lower_calls = []

    def lower(self):
        """Returns the lower case string."""
        self.lower_calls.append(str(self))
        return super().lower()


class _DeniedEntry:
    """File entry whose sub_file_entries raises AccessError."""

    name = "denied"
    path_spec = fake_path_spec.FakePathSpec(location="/denied")

    @property
    def sub_file_entries(self):
        """Raises AccessError."""
        raise errors.AccessError("denied")

    def IsAllocated(self):
        """Returns True."""
        return True

    def IsDirectory(self):
        """Returns True."""
        return True


class FindSpecTest(shared_test_lib.BaseTestCase):
    """Tests for the find specification."""

    # pylint: disable=protected-access

    def _CreateTestFileSystem(self):
        """Create a file system for testing.

        Returns:
          FakeFileSystem: file system for testing.
        """
        file_system_builder = fake_file_system_builder.FakeFileSystemBuilder()

        test_path = "/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        test_file_data = b"\n".join(
            [
                b'"""Digital Forensics Virtual File System (dfVFS).',
                b"",
                b"dfVFS, or Digital Forensics Virtual File System, is a Python module",
                b"that provides read-only access to file-system objects from various",
                b"storage media types and file formats.",
                b'"""',
            ]
        )
        file_system_builder.AddFile(test_path, test_file_data)

        return file_system_builder.file_system

    def testInitialize(self):
        """Test the __init__ function."""
        # typos:disable

        find_spec = file_system_searcher.FindSpec(
            location="location", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["location"])

        find_spec = file_system_searcher.FindSpec(
            location="/location", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["location"])

        find_spec = file_system_searcher.FindSpec(
            location="\\location", location_separator="\\"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["location"])

        find_spec = file_system_searcher.FindSpec(location=["location"])
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["location"])

        find_spec = file_system_searcher.FindSpec(
            location_glob="loca?ion", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(
            location_glob="/loca?ion", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(
            location_glob="\\loca?ion", location_separator="\\"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(location_glob=["loca?ion"])
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(
            location_regex="loca.ion", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(
            location_regex="/loca.ion", location_separator="/"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(
            location_regex="\\\\loca.ion", location_separator="\\"
        )
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        find_spec = file_system_searcher.FindSpec(location_regex=["loca.ion"])
        self.assertIsNotNone(find_spec)
        self.assertEqual(find_spec._location_segments, ["loca.ion"])

        with self.assertRaises(ValueError):
            find_spec = file_system_searcher.FindSpec(
                location="location", location_glob="loca?ion"
            )

        with self.assertRaises(ValueError):
            find_spec = file_system_searcher.FindSpec(
                location="location", location_separator=None
            )

        with self.assertRaises(TypeError):
            find_spec = file_system_searcher.FindSpec(location={})

        with self.assertRaises(TypeError):
            find_spec = file_system_searcher.FindSpec(location_glob={})

        with self.assertRaises(TypeError):
            find_spec = file_system_searcher.FindSpec(location_regex={})

        # typos:enable

    def testCheckFileEntryType(self):
        """Test the _CheckFileEntryType function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )

        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckFileEntryType(file_entry)
        self.assertTrue(result)

        file_entry = file_system.GetRootFileEntry()

        result = find_spec._CheckFileEntryType(file_entry)
        self.assertFalse(result)

        find_spec = file_system_searcher.FindSpec()

        result = find_spec._CheckFileEntryType(file_entry)
        self.assertIsNone(result)

    def testCheckIsAllocated(self):
        """Test the _CheckIsAllocated function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsAllocated(file_entry)
        self.assertTrue(result)

    def testCheckIsDevice(self):
        """Test the _CheckIsDevice function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsDevice(file_entry)
        self.assertFalse(result)

    def testCheckIsDirectory(self):
        """Test the _CheckIsDirectory function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsDirectory(file_entry)
        self.assertFalse(result)

    def testCheckIsFile(self):
        """Test the _CheckIsFile function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsFile(file_entry)
        self.assertTrue(result)

    def testCheckIsLink(self):
        """Test the _CheckIsLink function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsLink(file_entry)
        self.assertFalse(result)

    def testCheckIsPipe(self):
        """Test the _CheckIsPipe function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsPipe(file_entry)
        self.assertFalse(result)

    def testCheckIsSocket(self):
        """Test the _CheckIsSocket function."""
        file_system = self._CreateTestFileSystem()

        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        result = find_spec._CheckIsSocket(file_entry)
        self.assertFalse(result)

    def testCompareWithLocationSegment(self):
        """Test the _CompareWithLocationSegment function."""
        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec._CompareWithLocationSegment("__init__.py", 6)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("__init__.py", 0)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("__init__.py", 5)
        self.assertFalse(result)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/bogus.py",
            location_separator="/",
        )
        result = find_spec._CompareWithLocationSegment("__init__.py", 6)
        self.assertFalse(result)

    def testCompareWithLocationSegmentPrecompiled(self):
        """Test the _CompareWithLocationSegment function with precompiled segments."""
        location_segments = ["Usr", "LIB"]
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False, location=location_segments
        )
        self.assertEqual(find_spec._location_segments, ["Usr", "LIB"])
        self.assertEqual(find_spec._compiled_location_segments, ["usr", "lib"])

        result = find_spec._CompareWithLocationSegment("uSR", 1)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("lib", 2)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("lib", 1)
        self.assertFalse(result)

        # The location segments provided by the caller are not changed.
        self.assertEqual(location_segments, ["Usr", "LIB"])
        self.assertEqual(find_spec._location_segments, ["Usr", "LIB"])

        location_segments = ["us.", "l[a-z]+"]
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False, location_regex=location_segments
        )
        compiled_location_segments = find_spec._compiled_location_segments
        self.assertEqual(len(compiled_location_segments), 2)
        self.assertEqual(compiled_location_segments[0].pattern, "us.")
        self.assertTrue(compiled_location_segments[0].flags & re.IGNORECASE)

        result = find_spec._CompareWithLocationSegment("USR", 1)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("Lib", 2)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("lib64", 2)
        self.assertFalse(result)

        self.assertEqual(location_segments, ["us.", "l[a-z]+"])
        self.assertEqual(find_spec._location_segments, ["us.", "l[a-z]+"])

        # An invalid regular expression does not match and does not raise.
        find_spec = file_system_searcher.FindSpec(location_regex=["usr", "(lib"])
        self.assertIsNone(find_spec._compiled_location_segments[1])

        result = find_spec._CompareWithLocationSegment("usr", 1)
        self.assertTrue(result)

        result = find_spec._CompareWithLocationSegment("(lib", 2)
        self.assertFalse(result)

        # Glob matching uses fullmatch (rejects trailing newline) and inline
        # regex flags compile cleanly without anchor wrapping.
        glob_spec = file_system_searcher.FindSpec(location_glob="/passwd")
        self.assertTrue(glob_spec._CompareWithLocationSegment("passwd", 1))
        self.assertFalse(glob_spec._CompareWithLocationSegment("passwd\n", 1))

        inline_flag_spec = file_system_searcher.FindSpec(location_regex="/(?i)passwd")
        self.assertIsNotNone(inline_flag_spec._compiled_location_segments[0])
        self.assertTrue(inline_flag_spec._CompareWithLocationSegment("PASSWD", 1))

    def testConvertLocationGlob2Regex(self):
        """Test the _ConvertLocationGlob2Regex function."""
        find_spec = file_system_searcher.FindSpec()

        location_regex = find_spec._ConvertLocationGlob2Regex("/tmp/loca?ion")
        self.assertEqual(location_regex, "/tmp/loca.ion")

    def testSplitPath(self):
        """Test the _SplitPath function."""
        find_spec = file_system_searcher.FindSpec()

        path_segments = find_spec._SplitPath("/tmp/location", "/")
        self.assertEqual(path_segments, ["tmp", "location"])

    def testAtLastLocationSegment(self):
        """Test the AtLastLocationSegment function."""
        find_spec = file_system_searcher.FindSpec()

        result = find_spec.AtLastLocationSegment(6)
        self.assertFalse(result)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.AtLastLocationSegment(0)
        self.assertFalse(result)

        result = find_spec.AtLastLocationSegment(6)
        self.assertTrue(result)

        result = find_spec.AtLastLocationSegment(9)
        self.assertTrue(result)

    def testCompareLocation(self):
        """Test the CompareLocation function."""
        file_system = self._CreateTestFileSystem()

        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.CompareLocation(file_entry)
        self.assertTrue(result)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/bogus.py",
            location_separator="/",
        )
        result = find_spec.CompareLocation(file_entry)
        self.assertFalse(result)

    def testCompareNameWithLocationSegment(self):
        """Test the CompareNameWithLocationSegment function."""
        file_system = self._CreateTestFileSystem()

        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.CompareNameWithLocationSegment(file_entry, 6)
        self.assertTrue(result)

        result = find_spec.CompareNameWithLocationSegment(file_entry, 5)
        self.assertFalse(result)

        # Currently comparing against the root location segment always
        # returns True.
        result = find_spec.CompareNameWithLocationSegment(file_entry, 0)
        self.assertTrue(result)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/bogus.py",
            location_separator="/",
        )
        result = find_spec.CompareNameWithLocationSegment(file_entry, 6)
        self.assertFalse(result)

    def testCompareNameWithLocationSegmentPrecomputedName(self):
        """Test CompareNameWithLocationSegment with a precomputed name."""
        file_system = self._CreateTestFileSystem()

        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        for case_sensitive in (True, False):
            find_spec = file_system_searcher.FindSpec(
                location="/usr/lib/python2.7/site-packages/dfvfs/__INIT__.py",
                location_separator="/",
                case_sensitive=case_sensitive,
            )
            expected_result = find_spec.CompareNameWithLocationSegment(file_entry, 6)
            self.assertEqual(expected_result, not case_sensitive)

            result = find_spec.CompareNameWithLocationSegment(
                file_entry, 6, name="__init__.py", name_lower="__init__.py"
            )
            self.assertEqual(result, expected_result)

    def testFindLowersNameOncePerFileEntry(self):
        """Test the file entry name is lowered once for multiple find specs."""
        CountingString.lower_calls = []

        file_system = self._CreateTestFileSystem()
        mount_point = fake_path_spec.FakePathSpec(location="/")

        searcher = file_system_searcher.FileSystemSearcher(file_system, mount_point)

        locations = [
            ["usr", "lib", "python2.7", "site-packages", "dfvfs", "__INIT__.PY"],
            ["USR", "LIB", "python2.7", "SITE-PACKAGES", "dfvfs", "__init__.PY"],
            ["usr", "LIB", "python2.7", "site-packages", "DFVFS", "__init__.py"],
        ]
        find_specs = [
            file_system_searcher.FindSpec(location=location, case_sensitive=False)
            for location in locations
        ]

        original_property = fake_file_entry.FakeFileEntry.name
        fake_file_entry.FakeFileEntry.name = property(
            lambda self: CountingString(original_property.fget(self) or "")
        )
        try:
            results = [
                getattr(path_spec, "location", "")
                for path_spec in searcher.Find(find_specs=find_specs)
            ]
        finally:
            fake_file_entry.FakeFileEntry.name = original_property

        self.assertEqual(
            results, ["/usr/lib/python2.7/site-packages/dfvfs/__init__.py"] * 3
        )

        # Each file entry that is visited is lowered at most once, instead of
        # once per find specification.
        self.assertGreater(len(CountingString.lower_calls), 0)
        visited = {}
        for name in CountingString.lower_calls:
            visited[name] = visited.get(name, 0) + 1
        self.assertEqual(max(visited.values()), 1)

    def testCompareTraits(self):
        """Test the CompareTraits function."""
        file_system = self._CreateTestFileSystem()

        path_spec = fake_path_spec.FakePathSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py"
        )
        file_entry = file_system.GetFileEntryByPathSpec(path_spec)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.CompareTraits(file_entry)
        self.assertTrue(result)

    def testHasLocation(self):
        """Test the HasLocation function."""
        find_spec = file_system_searcher.FindSpec()

        result = find_spec.HasLocation()
        self.assertFalse(result)

        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.HasLocation()
        self.assertTrue(result)

    def testIsLastLocationSegment(self):
        """Test the IsLastLocationSegment function."""
        find_spec = file_system_searcher.FindSpec(
            location="/usr/lib/python2.7/site-packages/dfvfs/__init__.py",
            location_separator="/",
        )
        result = find_spec.IsLastLocationSegment(0)
        self.assertFalse(result)

        result = find_spec.IsLastLocationSegment(6)
        self.assertTrue(result)

        result = find_spec.IsLastLocationSegment(9)
        self.assertFalse(result)


class FileSystemSearcherTest(shared_test_lib.BaseTestCase):
    """Tests for the file system searcher."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_file = self._GetTestFilePath([])
        self._SkipIfPathNotExists(test_file)

        self._os_path_spec = os_path_spec.OSPathSpec(location=test_file)
        self._os_file_system = os_file_system.OSFileSystem(
            self._resolver_context, self._os_path_spec
        )
        # TODO: add RAW volume only test image.

        test_file = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        self._raw_path_spec = raw_path_spec.RawPathSpec(parent=path_spec)
        self._tsk_path_spec = tsk_path_spec.TSKPathSpec(
            location="/", parent=self._raw_path_spec
        )
        self._tsk_file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._tsk_file_system.Open()

    def testFind(self):
        """Test the Find function."""
        searcher = file_system_searcher.FileSystemSearcher(
            self._tsk_file_system, self._raw_path_spec
        )
        # Find all the file entries of type: FILE_ENTRY_TYPE_FILE.
        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_FILE]
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = [
            "/$AttrDef",
            "/$BadClus",
            "/$Bitmap",
            "/$Boot",
            "/$Extend/$ObjId",
            "/$Extend/$Quota",
            "/$Extend/$Reparse",
            "/$Extend/$RmMetadata/$Repair",
            "/$Extend/$RmMetadata/$TxfLog/$Tops",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLog.blf",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLogContainer00000000000000000001",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLogContainer00000000000000000002",
            "/$LogFile",
            "/$MFT",
            "/$MFTMirr",
            "/$Secure",
            "/$UpCase",
            "/$Volume",
            "/a_directory/another_file",
            "/a_directory/a_file",
            "/a_link",
            "/passwords.txt",
            "/System Volume Information/WPSettings.dat",
            "/System Volume Information/{3808876b-c176-4e48-b7ae-04046e6cc752}",
            (
                "/System Volume Information/{de81cc22-aa8b-11eb-9339-8cdcd4557abc}"
                "{3808876b-c176-4e48-b7ae-04046e6cc752}"
            ),
            (
                "/System Volume Information/{de81cc2b-aa8b-11eb-9339-8cdcd4557abc}"
                "{3808876b-c176-4e48-b7ae-04046e6cc752}"
            ),
            "/vss1",
            "/vss2",
        ]
        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries of type: FILE_ENTRY_TYPE_DIRECTORY.
        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_DIRECTORY]
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = [
            "/",
            "/$Extend",
            "/$Extend/$Deleted",
            "/$Extend/$RmMetadata",
            "/$Extend/$RmMetadata/$Txf",
            "/$Extend/$RmMetadata/$TxfLog",
            "/a_directory",
            "/System Volume Information",
        ]
        locations = []
        for path_spec in path_spec_generator:
            # Some versions of Sleuthkit include "/$OrphanFiles" some don't.
            location = getattr(path_spec, "location", "")
            if location != "/$OrphanFiles":
                locations.append(location)

        self.assertEqual(locations, expected_locations)

        # Find all the file entries of type: FILE_ENTRY_TYPE_LINK.
        find_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_LINK]
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = []

        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a location.
        find_spec1 = file_system_searcher.FindSpec(
            location="/$Extend/$RmMetadata", location_separator="/"
        )
        find_spec2 = file_system_searcher.FindSpec(
            location=["$Extend", "$RmMetadata", "$TxfLog", "$TxfLog.blf"]
        )
        find_spec3 = file_system_searcher.FindSpec(
            location="/PASSWORDS.TXT", location_separator="/"
        )
        path_spec_generator = searcher.Find(
            find_specs=[find_spec1, find_spec2, find_spec3]
        )
        self.assertIsNotNone(path_spec_generator)

        expected_locations = [
            "/$Extend/$RmMetadata",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLog.blf",
        ]
        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a case insensitive location.
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False, location="/PASSWORDS.TXT", location_separator="/"
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = ["/passwords.txt"]

        locations = []
        first_path_spec = None
        for path_spec in path_spec_generator:
            if not first_path_spec:
                first_path_spec = path_spec
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        test_relative_path = searcher.GetRelativePath(first_path_spec)
        self.assertEqual(test_relative_path, "/passwords.txt")

        # Find all the file entries with a location glob (including multi-wildcard
        # string globs that produce atomic groups in Python 3.11+ fnmatch).
        find_spec1 = file_system_searcher.FindSpec(
            location_glob="/*/$RmMetadata", location_separator="/"
        )
        find_spec2 = file_system_searcher.FindSpec(
            location_glob="/$Extend/$RmMetadata/*/*.blf", location_separator="/"
        )
        find_spec3 = file_system_searcher.FindSpec(
            location_glob="/PASSWORDS.TXT", location_separator="/"
        )
        path_spec_generator = searcher.Find(
            find_specs=[find_spec1, find_spec2, find_spec3]
        )
        self.assertIsNotNone(path_spec_generator)

        expected_locations = [
            "/$Extend/$RmMetadata",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLog.blf",
        ]
        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a location regular expression.
        find_spec1 = file_system_searcher.FindSpec(
            location_regex=r"/.*/\$RmMetadata", location_separator="/"
        )
        find_spec2 = file_system_searcher.FindSpec(
            location_regex=[r"\$Extend", r"\$RmMetadata", ".*", ".*[.]blf"]
        )
        find_spec3 = file_system_searcher.FindSpec(
            location_regex="/PASSWORDS.TXT", location_separator="/"
        )
        path_spec_generator = searcher.Find(
            find_specs=[find_spec1, find_spec2, find_spec3]
        )
        self.assertIsNotNone(path_spec_generator)

        expected_locations = [
            "/$Extend/$RmMetadata",
            "/$Extend/$RmMetadata/$TxfLog/$TxfLog.blf",
        ]
        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a case insensitive location glob.
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False, location_glob="/PASSWORDS.TXT", location_separator="/"
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = ["/passwords.txt"]

        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a case insensitive location regular
        # expression.
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False,
            location_regex="/PASSWORDS.TXT",
            location_separator="/",
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = ["/passwords.txt"]

        locations = []
        for path_spec in path_spec_generator:
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(locations, expected_locations)

        # Find all the file entries with a location glob.
        searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, self._os_path_spec
        )
        location = f"{os.path.sep:s}syslog.*"
        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False, location_glob=location, location_separator=os.path.sep
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = sorted(
            [
                self._GetTestFilePath(["syslog.aes"]),
                self._GetTestFilePath(["syslog.base16"]),
                self._GetTestFilePath(["syslog.base32"]),
                self._GetTestFilePath(["syslog.base64"]),
                self._GetTestFilePath(["syslog.bin.cpio"]),
                self._GetTestFilePath(["syslog.blowfish"]),
                self._GetTestFilePath(["syslog.bz2"]),
                self._GetTestFilePath(["syslog.crc.cpio"]),
                self._GetTestFilePath(["syslog.db"]),
                self._GetTestFilePath(["syslog.des3"]),
                self._GetTestFilePath(["syslog.gz"]),
                self._GetTestFilePath(["syslog.newc.cpio"]),
                self._GetTestFilePath(["syslog.lzma"]),
                self._GetTestFilePath(["syslog.odc.cpio"]),
                self._GetTestFilePath(["syslog.rc4"]),
                self._GetTestFilePath(["syslog.sgz"]),
                self._GetTestFilePath(["syslog.tgz"]),
                self._GetTestFilePath(["syslog.xz"]),
                self._GetTestFilePath(["syslog.Z"]),
                self._GetTestFilePath(["syslog.zlib"]),
            ]
        )
        locations = []
        first_path_spec = None
        for path_spec in path_spec_generator:
            if not first_path_spec:
                first_path_spec = path_spec
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(sorted(locations), expected_locations)

        _, path_separator, relative_path = locations[0].rpartition(os.path.sep)
        expected_relative_path = "".join([path_separator, relative_path])
        test_relative_path = searcher.GetRelativePath(first_path_spec)
        self.assertEqual(test_relative_path, expected_relative_path)

        # Find all the file entries with a location regular expression.
        searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, self._os_path_spec
        )
        if os.path.sep == "\\":
            location = "\\\\syslog[.].*"
        else:
            location = f"{os.path.sep:s}syslog[.].*"

        find_spec = file_system_searcher.FindSpec(
            case_sensitive=False,
            location_regex=location,
            location_separator=os.path.sep,
        )
        path_spec_generator = searcher.Find(find_specs=[find_spec])
        self.assertIsNotNone(path_spec_generator)

        expected_locations = sorted(
            [
                self._GetTestFilePath(["syslog.aes"]),
                self._GetTestFilePath(["syslog.base16"]),
                self._GetTestFilePath(["syslog.base32"]),
                self._GetTestFilePath(["syslog.base64"]),
                self._GetTestFilePath(["syslog.bin.cpio"]),
                self._GetTestFilePath(["syslog.blowfish"]),
                self._GetTestFilePath(["syslog.bz2"]),
                self._GetTestFilePath(["syslog.crc.cpio"]),
                self._GetTestFilePath(["syslog.db"]),
                self._GetTestFilePath(["syslog.des3"]),
                self._GetTestFilePath(["syslog.gz"]),
                self._GetTestFilePath(["syslog.newc.cpio"]),
                self._GetTestFilePath(["syslog.lzma"]),
                self._GetTestFilePath(["syslog.odc.cpio"]),
                self._GetTestFilePath(["syslog.rc4"]),
                self._GetTestFilePath(["syslog.sgz"]),
                self._GetTestFilePath(["syslog.tgz"]),
                self._GetTestFilePath(["syslog.xz"]),
                self._GetTestFilePath(["syslog.Z"]),
                self._GetTestFilePath(["syslog.zlib"]),
            ]
        )
        locations = []
        first_path_spec = None
        for path_spec in path_spec_generator:
            if not first_path_spec:
                first_path_spec = path_spec
            locations.append(getattr(path_spec, "location", ""))

        self.assertEqual(sorted(locations), expected_locations)

        _, path_separator, relative_path = locations[0].rpartition(os.path.sep)
        expected_relative_path = "".join([path_separator, relative_path])
        test_relative_path = searcher.GetRelativePath(first_path_spec)
        self.assertEqual(test_relative_path, expected_relative_path)

    def testFindSpecAndSearcherEdgeCases(self):
        """Tests additional FindSpec and FileSystemSearcher branches and errors."""
        file_system_builder = fake_file_system_builder.FakeFileSystemBuilder()
        file_system_builder.AddFile("/dir/file.txt", b"data")
        file_system = file_system_builder.file_system
        mount_point = fake_path_spec.FakePathSpec(location="/")
        file_path_spec = fake_path_spec.FakePathSpec(location="/dir/file.txt")
        file_entry = file_system.GetFileEntryByPathSpec(file_path_spec)

        # _CheckIsAllocated with is_allocated=None, and _CheckIsDevice/Pipe/Socket True.
        find_spec = file_system_searcher.FindSpec(is_allocated=None)
        self.assertIsNone(find_spec._CheckIsAllocated(file_entry))

        for entry_type in (
            definitions.FILE_ENTRY_TYPE_DEVICE,
            definitions.FILE_ENTRY_TYPE_PIPE,
            definitions.FILE_ENTRY_TYPE_SOCKET,
            definitions.FILE_ENTRY_TYPE_WHITEOUT,
        ):
            type_find_spec = file_system_searcher.FindSpec(
                file_entry_types=[entry_type]
            )
            self.assertFalse(type_find_spec._CheckFileEntryType(file_entry))

        # Block vs character device filters do not cross-match; generic DEVICE
        # matches all device types; WHITEOUT matches whiteout entries.
        block_entry = types.SimpleNamespace(
            entry_type=definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE,
            IsDevice=lambda: True,
            IsDirectory=lambda: False,
            IsFile=lambda: False,
            IsLink=lambda: False,
            IsPipe=lambda: False,
            IsSocket=lambda: False,
        )
        char_entry = types.SimpleNamespace(
            entry_type=definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE,
            IsDevice=lambda: True,
            IsDirectory=lambda: False,
            IsFile=lambda: False,
            IsLink=lambda: False,
            IsPipe=lambda: False,
            IsSocket=lambda: False,
        )
        whiteout_entry = types.SimpleNamespace(
            entry_type=definitions.FILE_ENTRY_TYPE_WHITEOUT,
            IsDevice=lambda: False,
            IsDirectory=lambda: False,
            IsFile=lambda: False,
            IsLink=lambda: False,
            IsPipe=lambda: False,
            IsSocket=lambda: False,
        )
        block_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE]
        )
        char_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE]
        )
        device_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_DEVICE]
        )
        whiteout_spec = file_system_searcher.FindSpec(
            file_entry_types=[definitions.FILE_ENTRY_TYPE_WHITEOUT]
        )
        self.assertTrue(block_spec._CheckFileEntryType(block_entry))
        self.assertFalse(block_spec._CheckFileEntryType(char_entry))
        self.assertTrue(char_spec._CheckFileEntryType(char_entry))
        self.assertFalse(char_spec._CheckFileEntryType(block_entry))
        self.assertTrue(device_spec._CheckFileEntryType(block_entry))
        self.assertTrue(device_spec._CheckFileEntryType(char_entry))
        self.assertTrue(whiteout_spec._CheckFileEntryType(whiteout_entry))
        self.assertFalse(whiteout_spec._CheckFileEntryType(block_entry))

        # Invalid regex returns False in _CompareWithLocationSegment.
        test_find_spec = file_system_searcher.FindSpec(location_regex=["[unclosed"])
        self.assertFalse(test_find_spec._CompareWithLocationSegment("abc", 1))

        # CompareLocation with None file_entry and ComparePathSpecLocation branches.
        location_find_spec = file_system_searcher.FindSpec(location="/dir/file.txt")
        self.assertFalse(location_find_spec.CompareLocation(None))
        self.assertFalse(
            file_system_searcher.FindSpec().ComparePathSpecLocation(
                file_path_spec, file_system
            )
        )
        # Shorter location than find_spec triggers IndexError -> False.
        deep_find_spec = file_system_searcher.FindSpec(location="/dir/file.txt/extra")
        self.assertFalse(
            deep_find_spec.ComparePathSpecLocation(file_path_spec, file_system)
        )

        # OS mount_point check when path_spec is outside mount_point -> ValueError.
        outside_os_path_spec = os_path_spec.OSPathSpec(location="/outside/path")
        with self.assertRaises(ValueError):
            location_find_spec.ComparePathSpecLocation(
                outside_os_path_spec,
                self._os_file_system,
                mount_point=self._os_path_spec,
            )

        # System-level mount-point checks enforce matching MountPathSpec parent
        # in both ComparePathSpecLocation and GetRelativePath.
        mount_a = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="MNT_A"
        )
        mount_b = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="MNT_B"
        )
        os_root_location = self._os_file_system.PATH_SEPARATOR
        os_file_location = self._os_file_system.JoinPath(["dir", "file.txt"])
        mounted_root_a = os_path_spec.OSPathSpec(
            location=os_root_location, parent=mount_a
        )
        bare_os_spec = os_path_spec.OSPathSpec(location=os_file_location)
        mounted_b_spec = os_path_spec.OSPathSpec(
            location=os_file_location, parent=mount_b
        )
        mounted_a_spec = os_path_spec.OSPathSpec(
            location=os_file_location, parent=mount_a
        )

        with self.assertRaises(ValueError):
            location_find_spec.ComparePathSpecLocation(
                bare_os_spec, self._os_file_system, mount_point=mounted_root_a
            )
        with self.assertRaises(ValueError):
            location_find_spec.ComparePathSpecLocation(
                mounted_b_spec, self._os_file_system, mount_point=mounted_root_a
            )
        with self.assertRaises(ValueError):
            location_find_spec.ComparePathSpecLocation(
                mounted_a_spec,
                self._os_file_system,
                mount_point=os_path_spec.OSPathSpec(location=os_root_location),
            )
        self.assertTrue(
            location_find_spec.ComparePathSpecLocation(
                mounted_a_spec, self._os_file_system, mount_point=mounted_root_a
            )
        )

        mounted_searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, mounted_root_a
        )
        self.assertEqual(
            mounted_searcher.GetRelativePath(mounted_a_spec), os_file_location
        )
        with self.assertRaises(errors.PathSpecError):
            mounted_searcher.GetRelativePath(bare_os_spec)
        with self.assertRaises(errors.PathSpecError):
            mounted_searcher.GetRelativePath(mounted_b_spec)

        unmounted_root_searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, os_path_spec.OSPathSpec(location=os_root_location)
        )
        with self.assertRaises(errors.PathSpecError):
            unmounted_root_searcher.GetRelativePath(mounted_b_spec)

        # CompareTraits when is_allocated does not match -> False.
        unallocated_find_spec = file_system_searcher.FindSpec(is_allocated=False)
        self.assertFalse(unallocated_find_spec.CompareTraits(file_entry))

        # FileSystemSearcher __init__ validation errors.
        with self.assertRaises(ValueError):
            file_system_searcher.FileSystemSearcher(None, mount_point)

        with self.assertRaises(errors.PathSpecError):
            file_system_searcher.FileSystemSearcher(
                self._os_file_system, types.SimpleNamespace()
            )

        # _FindInFileEntry catches AccessError on sub_file_entries.
        searcher = file_system_searcher.FileSystemSearcher(file_system, mount_point)
        results = list(
            searcher._FindInFileEntry(
                _DeniedEntry(), [file_system_searcher.FindSpec()], 0
            )
        )
        self.assertEqual(len(results), 1)

        # Find with default find_specs=None and empty list [] both work without
        # mutating the caller's list.
        default_path_specs = list(searcher.Find())
        self.assertGreater(len(default_path_specs), 0)

        caller_list = []
        all_path_specs = list(searcher.Find(find_specs=caller_list))
        self.assertEqual(caller_list, [])
        self.assertEqual(len(all_path_specs), len(default_path_specs))

        # ComparePathSpecLocation does not match descendants of a prefix path.
        parent_find_spec = file_system_searcher.FindSpec(location="/dir")
        self.assertFalse(
            parent_find_spec.ComparePathSpecLocation(file_path_spec, file_system)
        )

        # Sibling directory sharing a string prefix with OS mount point raises.
        sibling_os_spec = os_path_spec.OSPathSpec(
            location=f"{self._os_path_spec.location:s}_sibling/file.txt"
        )
        with self.assertRaises(ValueError):
            location_find_spec.ComparePathSpecLocation(
                sibling_os_spec, self._os_file_system, mount_point=self._os_path_spec
            )

        os_searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, self._os_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            os_searcher.GetRelativePath(sibling_os_spec)

        # Passing location="" alongside location_glob raises ValueError.
        with self.assertRaises(ValueError):
            file_system_searcher.FindSpec(location="", location_glob="/etc/passwd")

        # Regex alternation in location_regex is properly grouped before anchoring.
        alt_find_spec = file_system_searcher.FindSpec(location_regex="/foo|bar")
        self.assertTrue(alt_find_spec._CompareWithLocationSegment("foo", 1))
        self.assertTrue(alt_find_spec._CompareWithLocationSegment("bar", 1))
        self.assertFalse(alt_find_spec._CompareWithLocationSegment("foobaz", 1))
        self.assertFalse(alt_find_spec._CompareWithLocationSegment("xxbar", 1))

        # GetFileEntryByPathSpec and SplitPath delegation.
        self.assertIsNotNone(searcher.GetFileEntryByPathSpec(file_path_spec))
        self.assertEqual(searcher.SplitPath("/dir/file.txt"), ["dir", "file.txt"])

        # GetRelativePath error conditions.
        with self.assertRaises(errors.PathSpecError):
            searcher.GetRelativePath(types.SimpleNamespace())

        os_searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, self._os_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            os_searcher.GetRelativePath(outside_os_path_spec)
        with self.assertRaises(errors.PathSpecError):
            os_searcher.GetRelativePath(
                fake_path_spec.FakePathSpec(
                    location=f"{self._os_path_spec.location:s}/file.txt"
                )
            )

        tsk_searcher = file_system_searcher.FileSystemSearcher(
            self._tsk_file_system, self._raw_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            tsk_searcher.GetRelativePath(types.SimpleNamespace(location="/a"))

        with self.assertRaises(errors.PathSpecError):
            tsk_searcher.GetRelativePath(
                tsk_path_spec.TSKPathSpec(location="/a", parent=outside_os_path_spec)
            )

        # FindSpec(location="/") has a location defined (root only).
        root_find_spec = file_system_searcher.FindSpec(location="/")
        self.assertTrue(root_find_spec.HasLocation())
        self.assertEqual(
            [spec.location for spec in searcher.Find(find_specs=[root_find_spec])],
            ["/"],
        )

        # Cyclic directory graph with two ancestor back-edges terminates quickly.
        class _CyclicEntry:
            """Synthetic directory entry forming a 2-branch cycle."""

            def __init__(self, inode, location):
                self.name = location.rsplit("/", 1)[-1]
                self.path_spec = tsk_path_spec.TSKPathSpec(
                    inode=inode, location=location, parent=self._raw_parent
                )
                self._children = []

            _raw_parent = fake_path_spec.FakePathSpec(location="/cyclic.raw")

            def IsAllocated(self):
                """Returns True."""
                return True

            def IsDirectory(self):
                """Returns True."""
                return True

            @property
            def sub_file_entries(self):
                """Returns child entries."""
                return iter(self._children)

        root_cycle = _CyclicEntry(2, "/")
        child_cycle = _CyclicEntry(3, "/loop")
        root_cycle._children = [child_cycle]
        child_cycle._children = [root_cycle, root_cycle]
        cyclic_fs = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_TSK,
            GetRootFileEntry=lambda: root_cycle,
        )
        cyclic_searcher = file_system_searcher.FileSystemSearcher(
            cyclic_fs, _CyclicEntry._raw_parent
        )
        cyclic_results = list(cyclic_searcher.Find())
        self.assertEqual(len(cyclic_results), 4)

        # BackEndError on one corrupt subdirectory does not abort healthy siblings.
        class _BrokenSubdirEntry(_CyclicEntry):
            """Synthetic directory raising BackEndError on sub_file_entries."""

            @property
            def sub_file_entries(self):
                """Raises BackEndError."""
                raise errors.BackEndError("corrupt directory")

        good_leaf = _CyclicEntry(5, "/good.txt")
        setattr(good_leaf, "IsDirectory", lambda: False)
        unnamed_leaf = _CyclicEntry(6, "/unnamed")
        unnamed_leaf.name = None
        setattr(unnamed_leaf, "IsDirectory", lambda: False)
        broken_dir = _BrokenSubdirEntry(4, "/broken")
        bad_name_leaf = _CyclicEntry(7, "/bad_name")
        setattr(bad_name_leaf, "IsDirectory", lambda: False)

        class _BadNameEntry(_CyclicEntry):
            """Synthetic entry whose name property raises BackEndError."""

            @property
            def name(self):
                """Raises BackEndError."""
                raise errors.BackEndError("non UTF-8 name")

            @name.setter
            def name(self, _value):
                """No-op setter."""

            def IsDirectory(self):
                """Returns False."""
                return False

        bad_name_entry = _BadNameEntry(7, "/bad_name")
        root_mixed = _CyclicEntry(2, "/")
        root_mixed._children = [bad_name_entry, broken_dir, unnamed_leaf, good_leaf]
        mixed_fs = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_TSK,
            GetRootFileEntry=lambda: root_mixed,
            SplitPath=lambda path: [part for part in path.split("/") if part],
        )
        mixed_searcher = file_system_searcher.FileSystemSearcher(
            mixed_fs, _CyclicEntry._raw_parent
        )
        mixed_locations = [spec.location for spec in mixed_searcher.Find()]
        self.assertIn("/good.txt", mixed_locations)
        loc_results = list(
            mixed_searcher.Find(
                find_specs=[file_system_searcher.FindSpec(location="/good.txt")]
            )
        )
        self.assertEqual([spec.location for spec in loc_results], ["/good.txt"])

        # Mounted OSPathSpec with unresolved '..' segments is rejected by
        # GetRelativePath and FindSpec.ComparePathSpecLocation.
        sep = self._os_file_system.PATH_SEPARATOR
        mount_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="M"
        )
        sub_mount = os_path_spec.OSPathSpec(location=f"{sep:s}sub", parent=mount_parent)
        escape_spec = os_path_spec.OSPathSpec(
            location=f"{sep:s}sub{sep:s}..{sep:s}secret.txt", parent=mount_parent
        )
        os_sub_searcher = file_system_searcher.FileSystemSearcher(
            self._os_file_system, sub_mount
        )
        with self.assertRaises(errors.PathSpecError):
            os_sub_searcher.GetRelativePath(escape_spec)
        loc_find_spec = file_system_searcher.FindSpec(
            location=f"{sep:s}secret.txt", location_separator=sep
        )
        with self.assertRaises(ValueError):
            loc_find_spec.ComparePathSpecLocation(
                escape_spec, self._os_file_system, mount_point=sub_mount
            )

        # Non-system-level GetRelativePath rejects mismatched type_indicator.
        ntfs_like_fs = types.SimpleNamespace(
            PATH_SEPARATOR="\\",
            type_indicator=definitions.TYPE_INDICATOR_NTFS,
            SplitPath=lambda path: [part for part in path.split("\\") if part],
        )
        raw_mount = _CyclicEntry._raw_parent
        ntfs_searcher = file_system_searcher.FileSystemSearcher(ntfs_like_fs, raw_mount)
        wrong_backend_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/Windows/System32",
            parent=raw_mount,
        )
        with self.assertRaises(errors.PathSpecError):
            ntfs_searcher.GetRelativePath(wrong_backend_spec)

        # NormalizePathSegments pins Windows drive letters against '..' popping.
        self.assertIsNone(
            file_system_searcher.NormalizePathSegments(["C:", "..", "D:", "secret"])
        )
        self.assertEqual(
            file_system_searcher.NormalizePathSegments(["C:", "sub", "..", "file.txt"]),
            ["C:", "file.txt"],
        )


if __name__ == "__main__":
    unittest.main()
