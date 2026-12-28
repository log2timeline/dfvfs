#!/usr/bin/env python3
"""Tests for the storage media RAW image support helper functions."""

import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import raw_helper
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.path import raw_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class GlobRawFileTest(shared_test_lib.BaseTestCase):
    """The unit test for the storage media RAW image file glob functionality."""

    def _BuildFileFakeFileSystem(self, segment_filenames, segment_file_path_specs):
        """Builds a fake file system containing storage media RAW segment files.

        Args:
          segment_filenames (list[str]): segment filenames.
          segment_file_path_specs (list[PathSpec]): resulting segment file path
              specifications.

        Returns:
          FakeFileSystem: fake file system.
        """
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, path_spec)

        for segment_filename in segment_filenames:
            path = f"/{segment_filename:s}"

            file_system.AddFileEntry(path)
            segment_file_path_specs.append(fake_path_spec.FakePathSpec(location=path))

        return file_system

    def testGlobRawSinglecExtension(self):
        """Test the glob function for a RAW single extension scheme."""
        # Test single segment file: dd.
        segment_filenames = ["ímynd.dd"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/ímynd.dd")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test single segment file: dmg.
        segment_filenames = ["image.dmg"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.dmg")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test single segment file: img.
        segment_filenames = ["image.img"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.img")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test single segment file: raw.
        segment_filenames = ["image.raw"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.raw")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawAlphabeticalExtension(self):
        """Test the glob function for a RAW alphabetical extension scheme."""
        segment_filenames = ["image.aaa"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: aaa.
        path_spec = fake_path_spec.FakePathSpec(location="/image.aaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: aaa.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus.aaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: aaa-aak.
        segment_filenames = [
            "image.aaa",
            "image.aab",
            "image.aac",
            "image.aad",
            "image.aae",
            "image.aaf",
            "image.aag",
            "image.aah",
            "image.aai",
            "image.aaj",
            "image.aak",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.aaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: AAA-AAk.
        segment_filenames = [
            "image.AAA",
            "image.AAB",
            "image.AAC",
            "image.AAD",
            "image.AAE",
            "image.AAF",
            "image.AAG",
            "image.AAH",
            "image.AAI",
            "image.AAJ",
            "image.AAK",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.AAA")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawAlphabeticalSuffix(self):
        """Test the glob function for a RAW alphabetical suffix scheme."""
        segment_filenames = ["imageaaa"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: aaa.
        path_spec = fake_path_spec.FakePathSpec(location="/imageaaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: aaa.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogusaaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: aaa-aak.
        segment_filenames = [
            "imageaaa",
            "imageaab",
            "imageaac",
            "imageaad",
            "imageaae",
            "imageaaf",
            "imageaag",
            "imageaah",
            "imageaai",
            "imageaaj",
            "imageaak",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/imageaaa")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: AAA-AAk.
        segment_filenames = [
            "imageAAA",
            "imageAAB",
            "imageAAC",
            "imageAAD",
            "imageAAE",
            "imageAAF",
            "imageAAG",
            "imageAAH",
            "imageAAI",
            "imageAAJ",
            "imageAAK",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/imageAAA")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawAlphabeticalSuffixWithoutExtension(self):
        """Test the glob function for a RAW alphabetical suffix without extension."""
        for upper_case in (False, True):
            letters = "ABC" if upper_case else "abc"
            for prefix in ("split", "x"):
                if upper_case:
                    prefix = prefix.upper()
                segment_filenames = [f"{prefix:s}{letters[0]:s}{letters[0]:s}"]
                segment_filenames.append(f"{prefix:s}{letters[0]:s}{letters[1]:s}")
                segment_filenames.append(f"{prefix:s}{letters[0]:s}{letters[2]:s}")

                expected_segment_file_path_specs = []
                file_system = self._BuildFileFakeFileSystem(
                    segment_filenames, expected_segment_file_path_specs
                )

                path_spec = fake_path_spec.FakePathSpec(
                    location=f"/{segment_filenames[0]:s}"
                )
                path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

                segment_file_path_specs = raw_helper.RawGlobPathSpec(
                    file_system, path_spec
                )
                self.assertEqual(
                    segment_file_path_specs, expected_segment_file_path_specs
                )

    def testGlobRawNumericExtension(self):
        """Test the glob function for a RAW numeric extension scheme."""
        segment_filenames = ["image.000"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: 000.
        path_spec = fake_path_spec.FakePathSpec(location="/image.000")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: 000.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus.000")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 000-010.
        segment_filenames = [
            "image.000",
            "image.001",
            "image.002",
            "image.003",
            "image.004",
            "image.005",
            "image.006",
            "image.007",
            "image.008",
            "image.009",
            "image.010",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.000")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 001-010.
        segment_filenames = [
            "image.001",
            "image.002",
            "image.003",
            "image.004",
            "image.005",
            "image.006",
            "image.007",
            "image.008",
            "image.009",
            "image.010",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.001")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 1-10.
        segment_filenames = [
            "image.1",
            "image.2",
            "image.3",
            "image.4",
            "image.5",
            "image.6",
            "image.7",
            "image.8",
            "image.9",
            "image.10",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image.1")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawNumericSuffix(self):
        """Test the glob function for a RAW numeric suffix scheme."""
        segment_filenames = ["image1"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: 000.
        path_spec = fake_path_spec.FakePathSpec(location="/image1")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: 000.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus1")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 000-010.
        segment_filenames = [
            "image0",
            "image1",
            "image2",
            "image3",
            "image4",
            "image5",
            "image6",
            "image7",
            "image8",
            "image9",
            "image10",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image0")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 1-10.
        segment_filenames = [
            "image1",
            "image2",
            "image3",
            "image4",
            "image5",
            "image6",
            "image7",
            "image8",
            "image9",
            "image10",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image1")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 001-010.
        segment_filenames = [
            "image001",
            "image002",
            "image003",
            "image004",
            "image005",
            "image006",
            "image007",
            "image008",
            "image009",
            "image010",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image001")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawAsbExtension(self):
        """Test the glob function for a RAW ASB extension scheme."""
        segment_filenames = ["image001.asb"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: 001.
        path_spec = fake_path_spec.FakePathSpec(location="/image001.asb")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: 001.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus000.asb")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 001-010.
        segment_filenames = [
            "image001.asb",
            "image002.asb",
            "image003.asb",
            "image004.asb",
            "image005.asb",
            "image006.asb",
            "image007.asb",
            "image008.asb",
            "image009.asb",
            "image010.asb",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image001.asb")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawVMDKExtension(self):
        """Test the glob function for a RAW VMDK extension scheme."""
        segment_filenames = ["image-f001.vmdk"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test single segment file: 001.
        path_spec = fake_path_spec.FakePathSpec(location="/image-f001.vmdk")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: 001.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus-f000.vmdk")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: 001-010.
        segment_filenames = [
            "image-f001.vmdk",
            "image-f002.vmdk",
            "image-f003.vmdk",
            "image-f004.vmdk",
            "image-f005.vmdk",
            "image-f006.vmdk",
            "image-f007.vmdk",
            "image-f008.vmdk",
            "image-f009.vmdk",
            "image-f010.vmdk",
        ]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        path_spec = fake_path_spec.FakePathSpec(location="/image-f001.vmdk")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

    def testGlobRawNofMSuffix(self):
        """Test the glob function for a RAW #of# extension scheme."""
        segment_filenames = ["image.1of3", "image.2of3", "image.3of3"]
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            segment_filenames, expected_segment_file_path_specs
        )

        # Test multiple segment files: 1of3-3of3.
        path_spec = fake_path_spec.FakePathSpec(location="/image.1of3")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test missing segment file: 2of3.
        segment_filenames = ["image.1of3", "image.3of3"]
        file_system = self._BuildFileFakeFileSystem(segment_filenames, [])

        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, path_spec)

        # Test no segment files: 1of0.
        path_spec = fake_path_spec.FakePathSpec(location="/image.1of0")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        segment_file_path_specs = raw_helper.RawGlobPathSpec(file_system, path_spec)
        self.assertEqual(segment_file_path_specs, [])

        # Test invalid starting segment number: 2of3.
        path_spec = fake_path_spec.FakePathSpec(location="/image.2of3")
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, path_spec)

    def testGlobRawEdgeCases(self):
        """Tests RawGlobPathSpec error handling and edge cases."""
        file_system = self._BuildFileFakeFileSystem(
            [
                "image01",
                "image02",
                "image0001",
                "image0002",
                "image.01",
                "image.02",
                "image.0001",
                "image.0002",
            ],
            [],
        )

        # Missing parent path spec.
        path_spec = fake_path_spec.FakePathSpec(location="/image.raw")
        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, path_spec)

        # Parent path spec without location.
        parent_without_location = raw_path_spec.RawPathSpec(parent=path_spec)
        nested_path_spec = raw_path_spec.RawPathSpec(parent=parent_without_location)
        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, nested_path_spec)

        # Single extension that does not exist.
        missing_raw = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/missing.raw")
        )
        self.assertEqual(raw_helper.RawGlobPathSpec(file_system, missing_raw), [])

        # Filename without extension and without known suffix.
        test_path_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/plainimage")
        )
        self.assertEqual(raw_helper.RawGlobPathSpec(file_system, test_path_spec), [])

        # 2-digit and 4-digit numeric suffixes without extension.
        for first_name, expected in (
            ("image01", ["/image01", "/image02"]),
            ("image0001", ["/image0001", "/image0002"]),
            ("image.01", ["/image.01", "/image.02"]),
            ("image.0001", ["/image.0001", "/image.0002"]),
        ):
            test_path_spec = raw_path_spec.RawPathSpec(
                parent=fake_path_spec.FakePathSpec(location=f"/{first_name:s}")
            )
            results = raw_helper.RawGlobPathSpec(file_system, test_path_spec)
            self.assertEqual([item.location for item in results], expected)

        # Invalid numeric suffix and extension schemes (including Unicode digits).
        for test_location in (
            "/image2",
            "/image00001",
            "/image.2",
            "/image.00001",
            "/image\u00b2",
            "/image.\u00b2",
            "/image.\u00b2of2",
        ):
            test_path_spec = raw_path_spec.RawPathSpec(
                parent=fake_path_spec.FakePathSpec(location=test_location)
            )
            with self.assertRaises(errors.PathSpecError):
                raw_helper.RawGlobPathSpec(file_system, test_path_spec)

        # Nested parent_path_spec with non-None parent for alpha, numeric, and #of#.
        grandparent = fake_path_spec.FakePathSpec(location="/")
        for nested_location in ("/missing.aa", "/missing.01"):
            nested_parent = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK,
                location=nested_location,
                parent=grandparent,
            )
            nested_raw_path_spec = raw_path_spec.RawPathSpec(parent=nested_parent)
            self.assertEqual(
                raw_helper.RawGlobPathSpec(file_system, nested_raw_path_spec), []
            )

        nested_of_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/image.1of2", parent=grandparent
        )
        nested_of_path_spec = raw_path_spec.RawPathSpec(parent=nested_of_parent)
        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, nested_of_path_spec)

        # Alphabetical schema raises RuntimeError instead of looping forever
        # when all 26 single-letter segments (.a .. .z) exist.
        alpha_segments = []
        for index in range(26):
            suffix = chr(ord("a") + index)
            alpha_segments.append(f"image.{suffix:s}")
        alpha_file_system = self._BuildFileFakeFileSystem(alpha_segments, [])
        alpha_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/image.a")
        )
        with self.assertRaises(RuntimeError):
            raw_helper.RawGlobPathSpec(alpha_file_system, alpha_spec)

        # Root "/" raises PathSpecError instead of IndexError.
        root_raw_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/")
        )
        with self.assertRaises(errors.PathSpecError):
            raw_helper.RawGlobPathSpec(file_system, root_raw_spec)

        # Split VMDK inside a directory containing "-f" in its name.
        vmdk_expected = []
        vmdk_fs = self._BuildFileFakeFileSystem(
            ["case-files/disk-f001.vmdk", "case-files/disk-f002.vmdk"],
            vmdk_expected,
        )
        vmdk_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/case-files/disk-f001.vmdk")
        )
        self.assertEqual(raw_helper.RawGlobPathSpec(vmdk_fs, vmdk_spec), vmdk_expected)

        # Windows UNC and extended-length paths preserve prefixes when globbing.
        class _WindowsPathFileSystem:
            """Minimal file system using backslash separators for glob testing."""

            PATH_SEPARATOR = "\\"

            def __init__(self, existing_locations):
                """Initializes with known file locations."""
                self._existing_locations = set(existing_locations)

            def FileEntryExistsByPathSpec(self, path_spec):
                """Returns True if path_spec.location is in existing locations."""
                return path_spec.location in self._existing_locations

        for directory_prefix in (
            "\\\\server\\share\\images",
            "\\\\?\\C:\\images",
            "C:\\images",
        ):
            segment_1 = f"{directory_prefix:s}\\disk.001"
            segment_2 = f"{directory_prefix:s}\\disk.002"
            windows_fs = _WindowsPathFileSystem([segment_1, segment_2])
            windows_spec = raw_path_spec.RawPathSpec(
                parent=fake_path_spec.FakePathSpec(location=segment_1)
            )
            globbed = raw_helper.RawGlobPathSpec(windows_fs, windows_spec)
            self.assertEqual(
                [item.location for item in globbed], [segment_1, segment_2]
            )

        # Bare "001.vmdk" without "-f" separator returns no segments.
        bare_vmdk_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/001.vmdk")
        )
        self.assertEqual(raw_helper.RawGlobPathSpec(file_system, bare_vmdk_spec), [])

        # Zero-padded #of# segment filenames (01of10 .. 10of10) glob cleanly.
        padded_of_names = [f"image.{index:02d}of10" for index in range(1, 11)]
        padded_of_expected = []
        padded_of_fs = self._BuildFileFakeFileSystem(
            padded_of_names, padded_of_expected
        )
        padded_of_spec = raw_path_spec.RawPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/image.01of10")
        )
        self.assertEqual(
            raw_helper.RawGlobPathSpec(padded_of_fs, padded_of_spec),
            padded_of_expected,
        )

        # Non-string or NUL-containing parent location raises PathSpecError.
        for bad_location in (object(), "/image\x00.001"):
            bad_parent = fake_path_spec.FakePathSpec(location="/image.001")
            bad_parent.location = bad_location
            with self.assertRaises(errors.PathSpecError):
                raw_helper.RawGlobPathSpec(
                    file_system, raw_path_spec.RawPathSpec(parent=bad_parent)
                )


if __name__ == "__main__":
    unittest.main()
