#!/usr/bin/env python3
"""Tests for the storage media image path resolution helpers."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import image_helper
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class ImageHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the image_helper functions."""

    def testGetPathSpecIndex(self):
        """Tests the GetPathSpecIndex function."""
        parent_path_spec = fake_path_spec.FakePathSpec(location="/disk.raw")

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=0, parent=parent_path_spec
        )
        self.assertEqual(
            image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"), 0
        )

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/p2", parent=parent_path_spec
        )
        self.assertEqual(
            image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"), 1
        )

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=-1, parent=parent_path_spec
        )
        self.assertIsNone(image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, entry_index=True, parent=parent_path_spec
        )
        self.assertIsNone(image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/p0", parent=parent_path_spec
        )
        self.assertIsNone(image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"))

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM, location="/pbad", parent=parent_path_spec
        )
        self.assertIsNone(image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p"))

        # >4300-digit suffixes and non-string locations return None safely.
        huge_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APM,
            location="/p" + ("1" * 4301),
            parent=parent_path_spec,
        )
        self.assertIsNone(image_helper.GetPathSpecIndex(huge_spec, "entry_index", "/p"))
        self.assertIsNone(
            image_helper.GetPathSpecIndex(
                types.SimpleNamespace(location=123), "entry_index", "/p"
            )
        )

    def testNewSiblingPathSpec(self):
        """Tests the NewSiblingPathSpec function."""
        resolver_context = context.Context()
        root_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, root_spec)

        # File-entry identity properties (inode, mft_entry, identifier) are stripped.
        tsk_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            inode=42,
            location="/images/disk.001",
            parent=root_spec,
        )
        sibling = image_helper.NewSiblingPathSpec(
            file_system, tsk_spec, sibling_filename="disk.002"
        )
        self.assertEqual(sibling.location, "/images/disk.002")
        self.assertIsNone(sibling.inode)
        self.assertEqual(sibling.parent, root_spec)

        ntfs_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS,
            location="\\images\\disk.E01",
            mft_attribute=1,
            mft_entry=64,
            parent=root_spec,
        )
        ntfs_sibling = image_helper.NewSiblingPathSpec(
            file_system, ntfs_spec, sibling_location="\\images\\disk.E02"
        )
        self.assertEqual(ntfs_sibling.location, "\\images\\disk.E02")
        self.assertIsNone(ntfs_sibling.mft_entry)
        self.assertIsNone(ntfs_sibling.mft_attribute)

        # Root location without filename raises PathSpecError instead of IndexError.
        with self.assertRaises(errors.PathSpecError):
            image_helper.NewSiblingPathSpec(
                file_system, root_spec, sibling_filename="other.raw"
            )

        with self.assertRaises(errors.PathSpecError):
            image_helper.NewSiblingPathSpec(file_system, tsk_spec)

        with self.assertRaises(errors.PathSpecError):
            image_helper.NewSiblingPathSpec(
                file_system,
                types.SimpleNamespace(location=object()),
                sibling_filename="other.raw",
            )

        # Windows UNC, extended-length, and drive paths preserve prefixes.
        class _WindowsFakeFileSystem(fake_file_system.FakeFileSystem):
            """Fake file system using backslash path separators."""

            PATH_SEPARATOR = "\\"

        windows_fs = _WindowsFakeFileSystem(resolver_context, root_spec)
        for source_location, expected_location in (
            (
                "\\\\server\\share\\images\\disk.vmdk",
                "\\\\server\\share\\images\\disk-s001.vmdk",
            ),
            (
                "\\\\?\\C:\\images\\disk.vmdk",
                "\\\\?\\C:\\images\\disk-s001.vmdk",
            ),
            (
                "C:\\images\\disk.vmdk",
                "C:\\images\\disk-s001.vmdk",
            ),
        ):
            source_spec = fake_path_spec.FakePathSpec(location=source_location)
            windows_sibling = image_helper.NewSiblingPathSpec(
                windows_fs, source_spec, sibling_filename="disk-s001.vmdk"
            )
            self.assertEqual(windows_sibling.location, expected_location)

    def testSanitizeImageFilename(self):
        """Tests the SanitizeImageFilename function."""
        self.assertEqual(
            image_helper.SanitizeImageFilename("C:\\dir\\sub\\disk.vmdk"), "disk.vmdk"
        )
        self.assertEqual(
            image_helper.SanitizeImageFilename("a/..\\..\\disk.vmdk"), "disk.vmdk"
        )

        for bad_name in (
            None,
            "",
            ".",
            "..",
            "a/..",
            "a/..\\..",
            "C:disk.vmdk",
            "disk\x00.vmdk",
        ):
            with self.assertRaises(OSError):
                image_helper.SanitizeImageFilename(bad_name)


if __name__ == "__main__":
    unittest.main()
