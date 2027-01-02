#!/usr/bin/env python3
"""Tests for the VFS file system object interface."""

import types
import unittest

from dfdatetime import posix_time as dfdatetime_posix_time

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import file_system

from tests import test_lib as shared_test_lib


class TestFileSystem(file_system.FileSystem):
    """File system for testing."""

    # pylint: disable=abstract-method

    TYPE_INDICATOR = "test"


class FileSystemTest(shared_test_lib.BaseTestCase):
    """Tests the VFS file system object interface."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def testInitialize(self):
        """Test the __init__ function."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        with self.assertRaises(ValueError):
            file_system.FileSystem(self._resolver_context, path_spec)

    # TODO: add tests for type_indicator property.
    # TODO: add tests for _Close function.
    # TODO: add tests for _Open function.
    # TODO: add tests for BasenamePath function.
    # TODO: add tests for Close function.
    # TODO: add tests for DirnamePath function.
    # TODO: add tests for GetDataStreamByPathSpec function.
    # TODO: add tests for GetFileObjectByPathSpec function.
    # TODO: add tests for GetPathSegmentAndSuffix function.

    def testJoinPath(self):
        """Test the join path functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        test_file_system = TestFileSystem(self._resolver_context, path_spec)

        expected_path = "/test1/test2/test3"

        path = test_file_system.JoinPath(["test1", "test2", "test3"])
        self.assertEqual(path, expected_path)

        path = test_file_system.JoinPath(["/test1", "test2//", "test3/"])
        self.assertEqual(path, expected_path)

        path = test_file_system.JoinPath(["/test1/test2/", "/test3/"])
        self.assertEqual(path, expected_path)

        path = test_file_system.JoinPath(["/test1///test2", "test3"])
        self.assertEqual(path, expected_path)

    def testJoinPathWithSpecialPathSegments(self):
        """Test the join path functionality with special path segments."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        test_file_system = TestFileSystem(self._resolver_context, path_spec)

        # None and empty path segments are ignored.
        path = test_file_system.JoinPath([None, "test1", None, "test2", None])
        self.assertEqual(path, "/test1/test2")

        path = test_file_system.JoinPath(["", "test1", "", "test2", ""])
        self.assertEqual(path, "/test1/test2")

        path = test_file_system.JoinPath([None])
        self.assertEqual(path, "/")

        path = test_file_system.JoinPath([""])
        self.assertEqual(path, "/")

        path = test_file_system.JoinPath([])
        self.assertEqual(path, "/")

        # "." and ".." path segments are preserved since storage media and
        # archive formats can contain them as literal names.
        path = test_file_system.JoinPath([".", "test1", ".", "test2", "."])
        self.assertEqual(path, "/./test1/./test2/.")

        path = test_file_system.JoinPath(["..", "test1", "..", "test2", ".."])
        self.assertEqual(path, "/../test1/../test2/..")

    def testJoinPathFastPath(self):
        """Test the join path fast path against the generic implementation."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        test_file_system = TestFileSystem(self._resolver_context, path_spec)

        def _ReferenceJoinPath(path_segments):
            """Joins path segments without the fast path."""
            separator = test_file_system.PATH_SEPARATOR
            path_segments = [
                segment.split(separator) for segment in path_segments if segment
            ]
            path_segments = [
                element for sublist in path_segments for element in sublist
            ]
            path_segments = list(filter(None, path_segments))
            return "".join([separator, separator.join(path_segments)])

        values = [
            None,
            "",
            "/",
            "//",
            "a",
            "/a",
            "a/",
            "/a/",
            "/a//b",
            "/a/b",
            "a/b",
            ".",
            "/.",
            "/./a",
            "..",
            "/a/..",
            "/a b",
            "\u00e9",
        ]
        for location in values:
            for name in values:
                self.assertEqual(
                    test_file_system.JoinPath([location, name]),
                    _ReferenceJoinPath([location, name]),
                    msg=f"{location!r} {name!r}",
                )

        for segments in ([], ["a"], ["/a", "b", "c"], ["", "", ""]):
            self.assertEqual(
                test_file_system.JoinPath(segments), _ReferenceJoinPath(segments)
            )

    # TODO: add tests for Open function.

    def testSplitPath(self):
        """Test the split path functionality."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )

        test_file_system = TestFileSystem(self._resolver_context, path_spec)

        expected_path_segments = ["test1", "test2", "test3"]

        path_segments = test_file_system.SplitPath("/test1/test2/test3")
        self.assertEqual(path_segments, expected_path_segments)

        path_segments = test_file_system.SplitPath("/test1/test2/test3/")
        self.assertEqual(path_segments, expected_path_segments)

        path_segments = test_file_system.SplitPath("/test1///test2/test3")
        self.assertEqual(path_segments, expected_path_segments)

    def testOpenAndPathHelpers(self):
        """Tests FileSystem.Open errors, GetDataStreamByPathSpec,
        GetFileObjectByPathSpec."""
        # Missing path_spec raises ValueError; unsupported mode raises ValueError;
        # already open raises OSError.
        file_system_no_path_spec = TestFileSystem(self._resolver_context, None)
        with self.assertRaises(ValueError):
            file_system_no_path_spec.Open()

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )
        with self.assertRaises(ValueError):
            file_system_no_path_spec.Open(path_spec=path_spec, mode="wb")

        file_system_no_path_spec.Open(path_spec=path_spec)
        with self.assertRaises(OSError):
            file_system_no_path_spec.Open()

        # GetDataStreamByPathSpec / GetFileObjectByPathSpec missing vs present.
        self.assertIsNone(file_system_no_path_spec.GetDataStreamByPathSpec(path_spec))
        self.assertIsNone(file_system_no_path_spec.GetFileObjectByPathSpec(path_spec))

        fake_entry = types.SimpleNamespace(
            GetDataStream=lambda name: f"ds:{name!s}",
            GetFileObject=lambda: "file_object",
        )
        setattr(
            file_system_no_path_spec,
            "GetFileEntryByPathSpec",
            lambda _path_spec: fake_entry,
        )
        self.assertEqual(
            file_system_no_path_spec.GetDataStreamByPathSpec(path_spec), "ds:"
        )
        self.assertEqual(
            file_system_no_path_spec.GetFileObjectByPathSpec(path_spec), "file_object"
        )

        # GetPathSegmentAndSuffix when base_path/path is None, doesn't match,
        # or shares a name prefix without a path separator boundary.
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix(None, "/a"), (None, None)
        )
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix("/a", "/b"), (None, None)
        )
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix("dir", "dir2/file.txt"),
            (None, None),
        )
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix("dir", "dirx"),
            (None, None),
        )
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix("dir", "dir"),
            ("", ""),
        )
        self.assertEqual(
            file_system_no_path_spec.GetPathSegmentAndSuffix("dir", "dir/sub/a.txt"),
            ("sub", "a.txt"),
        )
        self.assertEqual(file_system_no_path_spec.BasenamePath("/dir//"), "dir")
        self.assertEqual(file_system_no_path_spec.DirnamePath("//file.txt"), "")
        self.assertEqual(file_system_no_path_spec.DirnamePath("/dir//file.txt"), "/dir")

    def testTimestampProperties(self):
        """Tests the default volume timestamp properties and helper."""
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )
        test_file_system = TestFileSystem(self._resolver_context, path_spec)
        self.assertIsNone(test_file_system.backup_time)
        self.assertIsNone(test_file_system.creation_time)
        self.assertIsNone(test_file_system.last_checked_time)
        self.assertIsNone(test_file_system.last_mount_time)
        self.assertIsNone(test_file_system.last_written_time)
        self.assertIsNone(test_file_system.modification_time)
        self.assertIsNone(test_file_system.unmount_time)

        def _RaiseOSError():
            """Raises OSError."""
            raise OSError("read error")

        # pylint: disable=protected-access
        date_time = test_file_system._GetVolumeDateTimeValue(
            lambda: 1626962851, dfdatetime_posix_time.PosixTime
        )
        self.assertIsNotNone(date_time)
        self.assertEqual(
            date_time.CopyToDateTimeStringISO8601(), "2021-07-22T14:07:31+00:00"
        )
        self.assertIsNone(
            test_file_system._GetVolumeDateTimeValue(
                lambda: 0, dfdatetime_posix_time.PosixTime
            )
        )
        self.assertIsNone(
            test_file_system._GetVolumeDateTimeValue(
                _RaiseOSError, dfdatetime_posix_time.PosixTime
            )
        )


if __name__ == "__main__":
    unittest.main()
