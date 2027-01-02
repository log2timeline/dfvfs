#!/usr/bin/env python3
"""Tests for the Overlay file system implementation."""

import io
import unittest

from dfvfs.helpers import file_system_searcher
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import attribute
from dfvfs.vfs import fake_file_entry
from dfvfs.vfs import fake_file_system
from dfvfs.vfs import overlay_file_system

from tests import test_lib as shared_test_lib


class _FakeExtendedAttribute(attribute.Attribute):
    """Minimal extended attribute helper for testing opaque overlay dirs."""

    def __init__(self, name, value):
        """Initializes a fake extended attribute."""
        super().__init__()
        self._buffer = io.BytesIO(value)
        self.name = name

    # pylint: disable=invalid-name

    def read(self, size=None):
        """Reads bytes from the attribute value."""
        return self._buffer.read(size)

    def seek(self, offset, whence=0):
        """Seeks within the attribute value."""
        self._buffer.seek(offset, whence)


class _XattrFakeFileSystem(fake_file_system.FakeFileSystem):
    """FakeFileSystem subclass that attaches custom attributes by path."""

    def __init__(self, resolver_context, path_spec):
        """Initializes the fake file system with an attribute map."""
        super().__init__(resolver_context, path_spec)
        self._attributes_by_path = {}

    def SetAttributes(self, path, attributes):
        """Attaches attributes to a path."""
        self._attributes_by_path[path] = list(attributes)

    def GetFileEntryByPath(self, path):
        """Retrieves a fake file entry with any configured attributes."""
        file_entry = super().GetFileEntryByPath(path)
        if file_entry is not None and path in self._attributes_by_path:
            # pylint: disable=protected-access
            file_entry._attributes = list(self._attributes_by_path[path])
        return file_entry


class OverlayFileSystemTestWithEXT4(shared_test_lib.BaseTestCase):
    """Tests the Overlay file system on an ext4 image."""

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

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Tests the open and close functionality."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self.assertIsNotNone(file_system)
        file_system.Open()

    def testResolverAndCaching(self):
        """Tests Resolver opening and Context caching for OverlayFileSystem."""
        root_fs = resolver.Resolver.OpenFileSystem(
            self._overlay_path_spec, resolver_context=self._resolver_context
        )
        file_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/c.txt",
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )
        file_fs = resolver.Resolver.OpenFileSystem(
            file_spec, resolver_context=self._resolver_context
        )
        self.assertIs(root_fs, file_fs)

        # A different layer configuration resolves to a distinct cached FS.
        lower_only_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=self._lower_path_specs,
        )
        lower_only_fs = resolver.Resolver.OpenFileSystem(
            lower_only_spec, resolver_context=self._resolver_context
        )
        self.assertIsNot(root_fs, lower_only_fs)

        file_entry = resolver.Resolver.OpenFileEntry(
            file_spec, resolver_context=self._resolver_context
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "c.txt")

    def testFileEntryExistsByPathSpec(self):
        """Tests the FileEntryExistsByPathSpec function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        self.assertTrue(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/c.txt")
            )
        )
        self.assertTrue(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/a.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/bogus.txt")
            )
        )
        # Whiteouts and nested paths under whiteout or opaque dirs do not exist.
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/1.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/deletedir")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/deletedir/delete.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/replacedir/replace.txt")
            )
        )
        self.assertTrue(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/replacedir/replace2.txt")
            )
        )
        # Trailing slash on regular file and escaping root are rejected.
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/c.txt/")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/../c.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/c.txt\x00")
            )
        )

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/c.txt")
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "c.txt")

        file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/testdir/d.txt")
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "d.txt")

        file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/testdir/b.txt")
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "b.txt")

        no_file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/bogus.txt")
        )
        self.assertIsNone(no_file_entry)

    def testGetRootFileEntry(self):
        """Tests the GetRootFileEntry function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")
        self.assertTrue(file_entry.IsRoot())
        self.assertTrue(file_entry.IsDirectory())

    def testFileSystemSearcher(self):
        """Tests searching an OverlayFileSystem with FileSystemSearcher."""
        file_system = resolver.Resolver.OpenFileSystem(
            self._overlay_path_spec, resolver_context=self._resolver_context
        )
        searcher = file_system_searcher.FileSystemSearcher(
            file_system, self._overlay_path_spec
        )

        found_paths = sorted(
            searcher.GetRelativePath(path_spec) for path_spec in searcher.Find()
        )
        self.assertEqual(
            found_paths,
            [
                "/",
                "/a.txt",
                "/c.txt",
                "/newdir",
                "/newdir/e.txt",
                "/replacedir",
                "/replacedir/replace2.txt",
                "/testdir",
                "/testdir/b.txt",
                "/testdir/d.txt",
            ],
        )

        # Sub-directory mount point strips prefix cleanly.
        sub_mount = file_system.NewOverlayPathSpec("/testdir")
        sub_searcher = file_system_searcher.FileSystemSearcher(file_system, sub_mount)
        find_spec = file_system_searcher.FindSpec(location="/b.txt")
        matches = list(sub_searcher.Find(find_specs=[find_spec]))
        self.assertEqual(len(matches), 1)
        self.assertEqual(sub_searcher.GetRelativePath(matches[0]), "/b.txt")


class OverlayFileSystemTestWithXFS(shared_test_lib.BaseTestCase):
    """Tests the Overlay file system on an XFS image."""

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

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenAndClose(self):
        """Tests the open and close functionality."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        self.assertIsNotNone(file_system)
        file_system.Open()

    def testFileEntryExistsByPathSpec(self):
        """Tests the FileEntryExistsByPathSpec function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        self.assertTrue(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/c.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/bogus.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/1.txt")
            )
        )
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/replacedir/replace.txt")
            )
        )

    def testGetFileEntryByPathSpec(self):
        """Tests the GetFileEntryByPathSpec function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/c.txt")
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "c.txt")

        file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/testdir/d.txt")
        )
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "d.txt")

        no_file_entry = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/bogus.txt")
        )
        self.assertIsNone(no_file_entry)

    def testGetRootFileEntry(self):
        """Tests the GetRootFileEntry function."""
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, self._overlay_path_spec
        )
        file_system.Open()

        file_entry = file_system.GetRootFileEntry()
        self.assertIsNotNone(file_entry)
        self.assertEqual(file_entry.name, "")


class OverlayFileSystemMultiLayerTest(shared_test_lib.BaseTestCase):
    """Tests multi-layer, opaque, whiteout, and type-shadowing semantics."""

    def setUp(self):
        """Sets up a 3-layer fake overlay (upper, lower1, lower2)."""
        self._resolver_context = context.Context()
        fake_root_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/"
        )
        self._fake_fs = _XattrFakeFileSystem(self._resolver_context, fake_root_spec)
        self._fake_fs.Open()

        # Bottom layer: lower2
        self._fake_fs.AddFileEntry(
            "/lower2", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/lower2/shared.txt", file_data=b"lower2")
        self._fake_fs.AddFileEntry("/lower2/recreated.txt", file_data=b"old lower2")
        self._fake_fs.AddFileEntry(
            "/lower2/opaque_mid", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry(
            "/lower2/opaque_mid/deep",
            file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY,
        )
        self._fake_fs.AddFileEntry(
            "/lower2/opaque_mid/deep/hidden.txt", file_data=b"hidden"
        )
        self._fake_fs.AddFileEntry(
            "/lower2/dir_to_file", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/lower2/dir_to_file/child.txt", file_data=b"child")
        self._fake_fs.AddFileEntry("/lower2/file_to_dir", file_data=b"was file")

        # Middle layer: lower1
        self._fake_fs.AddFileEntry(
            "/lower1", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/lower1/shared.txt", file_data=b"lower1")
        self._fake_fs.AddFileEntry(
            "/lower1/recreated.txt",
            file_entry_type=definitions.FILE_ENTRY_TYPE_WHITEOUT,
        )
        self._fake_fs.AddFileEntry(
            "/lower1/opaque_mid", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/lower1/opaque_mid/mid.txt", file_data=b"mid")
        self._fake_fs.SetAttributes(
            "/lower1/opaque_mid",
            [_FakeExtendedAttribute("user.overlay.opaque", b"y")],
        )

        # Top layer: upper
        self._fake_fs.AddFileEntry(
            "/upper", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/upper/recreated.txt", file_data=b"new upper")
        self._fake_fs.AddFileEntry(
            "/upper/opaque_mid", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/upper/opaque_mid/top.txt", file_data=b"top")
        self._fake_fs.AddFileEntry("/upper/dir_to_file", file_data=b"now a file")
        self._fake_fs.AddFileEntry(
            "/upper/file_to_dir", file_entry_type=definitions.FILE_ENTRY_TYPE_DIRECTORY
        )
        self._fake_fs.AddFileEntry("/upper/file_to_dir/inside.txt", file_data=b"inside")

        # Non-directory layer target for error testing.
        self._fake_fs.AddFileEntry("/not_a_dir", file_data=b"nope")

        self._resolver_context.CacheFileSystem(fake_root_spec, self._fake_fs)

        self._lower1_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/lower1"
        )
        self._lower2_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/lower2"
        )
        self._upper_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/upper"
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testMultiLayerPrecedenceAndShadowing(self):
        """Tests 3-layer merge, user.overlay.opaque, whiteouts, and type shadowing."""
        overlay_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=[self._lower1_spec, self._lower2_spec],
            upper_path_spec=self._upper_spec,
        )
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, overlay_spec
        )
        file_system.Open()

        # lower1 wins over lower2 for shared.txt.
        shared = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/shared.txt")
        )
        self.assertIsNotNone(shared)
        self.assertEqual(shared.GetFileObject().read(), b"lower1")

        # upper recreates a file whited out in lower1.
        recreated = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/recreated.txt")
        )
        self.assertIsNotNone(recreated)
        self.assertEqual(recreated.GetFileObject().read(), b"new upper")

        # opaque_mid merges upper + lower1, hides lower2 and nested paths under it.
        opaque_dir = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/opaque_mid")
        )
        self.assertIsNotNone(opaque_dir)
        self.assertEqual(
            sorted(sub.name for sub in opaque_dir.sub_file_entries),
            ["mid.txt", "top.txt"],
        )
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(
                file_system.NewOverlayPathSpec("/opaque_mid/deep")
            )
        )
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(
                file_system.NewOverlayPathSpec("/opaque_mid/deep/hidden.txt")
            )
        )

        # File in upper shadows directory in lower2 and hides its children.
        dir_to_file = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/dir_to_file")
        )
        self.assertIsNotNone(dir_to_file)
        self.assertTrue(dir_to_file.IsFile())
        self.assertFalse(dir_to_file.IsDirectory())
        self.assertEqual(dir_to_file.GetFileObject().read(), b"now a file")
        self.assertIsNone(
            file_system.GetFileEntryByPathSpec(
                file_system.NewOverlayPathSpec("/dir_to_file/child.txt")
            )
        )

        # Directory in upper shadows file in lower2 cleanly.
        file_to_dir = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/file_to_dir")
        )
        self.assertIsNotNone(file_to_dir)
        self.assertTrue(file_to_dir.IsDirectory())
        self.assertEqual(
            [sub.name for sub in file_to_dir.sub_file_entries], ["inside.txt"]
        )

    def testLowerOnlyReadOnlyOverlay(self):
        """Tests a read-only overlay with only lower layers (no upper layer)."""
        overlay_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=[self._lower1_spec, self._lower2_spec],
        )
        file_system = overlay_file_system.OverlayFileSystem(
            self._resolver_context, overlay_spec
        )
        file_system.Open()

        # Whiteout in lower1 hides lower2/recreated.txt when no upper exists.
        self.assertFalse(
            file_system.FileEntryExistsByPathSpec(
                file_system.NewOverlayPathSpec("/recreated.txt")
            )
        )
        shared = file_system.GetFileEntryByPathSpec(
            file_system.NewOverlayPathSpec("/shared.txt")
        )
        self.assertEqual(shared.GetFileObject().read(), b"lower1")

    def testOpenInvalidLayers(self):
        """Tests Open errors for missing or non-directory layers."""
        missing_layer = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/does_not_exist"
        )
        bad_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=[missing_layer],
        )
        with self.assertRaises(errors.BackEndError):
            overlay_file_system.OverlayFileSystem(
                self._resolver_context, bad_spec
            ).Open()

        not_a_dir_layer = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/not_a_dir"
        )
        bad_dir_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OVERLAY,
            location="/",
            lower_path_specs=[not_a_dir_layer],
        )
        with self.assertRaises(errors.BackEndError):
            overlay_file_system.OverlayFileSystem(
                self._resolver_context, bad_dir_spec
            ).Open()

        # Ensure FakeFileEntry type checks don't silently fail.
        self.assertIsInstance(
            self._fake_fs.GetFileEntryByPathSpec(not_a_dir_layer),
            fake_file_entry.FakeFileEntry,
        )


if __name__ == "__main__":
    unittest.main()
