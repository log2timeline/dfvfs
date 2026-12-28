#!/usr/bin/env python3
"""Tests for the EWF image support helper functions."""

import types
import unittest

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import ewf_helper
from dfvfs.path import ewf_path_spec
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class GlobEWFFileTest(shared_test_lib.BaseTestCase):
    """The unit test for the EWF image file glob functionality."""

    def _BuildFileFakeFileSystem(
        self, filename, number_of_segments, segment_file_path_specs
    ):
        """Builds a fake file system containing EWF segment files.

        Args:
          filename (str): filename of the first segment file with extension.
          number_of_segments (int): number of segments.
          segment_file_path_specs (list[PathSpec]): resulting segment file path
              specifications.

        Returns:
          FakeFileSystem: fake file system.
        """
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, path_spec)

        filename, _, extension = filename.partition(".")
        number_of_segments += 1

        for segment_number in range(1, number_of_segments):
            if segment_number < 100:
                first_letter = extension[0]
                if extension[1] == "x":
                    path = f"/{filename:s}.{first_letter:s}x{segment_number:02d}"
                else:
                    path = f"/{filename:s}.{first_letter:s}{segment_number:02d}"
            else:
                segment_index = segment_number - 100
                segment_index, remainder = divmod(segment_index, 26)

                if extension[0].islower():
                    third_letter = chr(ord("a") + remainder)
                else:
                    third_letter = chr(ord("A") + remainder)

                segment_index, remainder = divmod(segment_index, 26)

                if extension[0].islower():
                    second_letter = chr(ord("a") + remainder)
                else:
                    second_letter = chr(ord("A") + remainder)

                if extension[1] == "x":
                    first_letter = extension[0]
                    second_prefix_letter = chr(ord("x") + segment_index)
                    path = (
                        f"/{filename:s}.{first_letter:s}{second_prefix_letter:s}"
                        f"{second_letter:s}{third_letter:s}"
                    )
                else:
                    first_letter = chr(ord(extension[0]) + segment_index)
                    path = (
                        f"/{filename:s}.{first_letter:s}{second_letter:s}"
                        f"{third_letter:s}"
                    )

            file_system.AddFileEntry(path)
            path_spec = fake_path_spec.FakePathSpec(location=path)
            segment_file_path_specs.append(path_spec)

        return file_system

    def testGlobE01(self):
        """Test the glob function."""
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 1, expected_segment_file_path_specs
        )
        # Test single segment file: E01.
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: E01.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: E01-E10.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 10, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: E01-E99,EAA.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 100, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: E01-E99,EAA-EBA.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 126, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: E01-E99,EAA-EZZ.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 775, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test maximum legal segment files: E01-E99,EAA-ZZZ (14971 segments).
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "ext2.E01", 14971, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/ext2.E01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)
        self.assertEqual(segment_file_path_specs[-1].location, "/ext2.ZZZ")

    def testGlobEx01(self):
        """Test the glob function."""
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 1, expected_segment_file_path_specs
        )
        # Test single segment file: Ex01.
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: Ex01.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: Ex01-Ex10.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 10, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: Ex01-Ex99,ExAA.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 100, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # typos:ignore
        # Test multiple segment files: Ex01-Ex99,ExAA-ExBA.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 126, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: Ex01-Ex99,ExAA-ExZZ.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 775, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files across ExZZ -> EyAA boundary (776 segments).
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 776, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)
        self.assertEqual(segment_file_path_specs[-1].location, "/image.EyAA")

        # Test maximum legal EWF2 segment files: Ex01-Ex99,ExAA-EzZZ (2127 segments).
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.Ex01", 2127, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.Ex01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)
        self.assertEqual(segment_file_path_specs[-1].location, "/image.EzZZ")

    def testGlobs01(self):
        """Test the glob function."""
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 1, expected_segment_file_path_specs
        )
        # Test single segment file: s01.
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test non exiting segment file: s01.
        expected_segment_file_path_specs = []

        path_spec = fake_path_spec.FakePathSpec(location="/bogus.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: s01-s10.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 10, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: s01-s99,saa.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 100, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: s01-s99,saa-sba.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 126, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test multiple segment files: s01-s99,saa-szz.
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 775, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)

        # Test maximum legal segment files: s01-s99,saa-zzz (5507 segments).
        expected_segment_file_path_specs = []
        file_system = self._BuildFileFakeFileSystem(
            "image.s01", 5507, expected_segment_file_path_specs
        )
        path_spec = fake_path_spec.FakePathSpec(location="/image.s01")
        path_spec = ewf_path_spec.EWFPathSpec(parent=path_spec)

        segment_file_path_specs = ewf_helper.EWFGlobPathSpec(file_system, path_spec)
        self.assertEqual(
            len(segment_file_path_specs), len(expected_segment_file_path_specs)
        )
        self.assertEqual(segment_file_path_specs, expected_segment_file_path_specs)
        self.assertEqual(segment_file_path_specs[-1].location, "/image.zzz")

    def testGlobErrorAndNestedParent(self):
        """Tests EWFGlobPathSpec error cases and nested parent path spec."""
        resolver_context = context.Context()
        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, root_path_spec)

        # Missing parent.
        with self.assertRaises(errors.PathSpecError):
            ewf_helper.EWFGlobPathSpec(
                file_system, types.SimpleNamespace(HasParent=lambda: False)
            )

        # Parent missing location.
        with self.assertRaises(errors.PathSpecError):
            ewf_helper.EWFGlobPathSpec(
                file_system,
                types.SimpleNamespace(
                    HasParent=lambda: True, parent=types.SimpleNamespace()
                ),
            )

        # Invalid segment extension, trailing dot, and dotless name.
        for bad_location in ("/image.bad", "/image.", "E01"):
            test_path_spec = ewf_path_spec.EWFPathSpec(
                parent=fake_path_spec.FakePathSpec(location=bad_location)
            )
            with self.assertRaises(errors.PathSpecError):
                ewf_helper.EWFGlobPathSpec(file_system, test_path_spec)

        # Nested parent_path_spec (parent_path_spec.parent is not None).
        nested_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/image.E01", parent=root_path_spec
        )
        nested_ewf_path_spec = ewf_path_spec.EWFPathSpec(parent=nested_parent)
        self.assertEqual(
            ewf_helper.EWFGlobPathSpec(file_system, nested_ewf_path_spec), []
        )

        # Lowercase .ex01 and uppercase .S01 segment schemes glob cleanly.
        for first_name in ("image.ex01", "image.S01"):
            expected = []
            scheme_fs = self._BuildFileFakeFileSystem(first_name, 3, expected)
            scheme_spec = ewf_path_spec.EWFPathSpec(
                parent=fake_path_spec.FakePathSpec(location=f"/{first_name:s}")
            )
            self.assertEqual(
                ewf_helper.EWFGlobPathSpec(scheme_fs, scheme_spec), expected
            )

        # Non-string or NUL-containing parent location raises PathSpecError.
        for bad_location in (object(), "/image\x00.E01"):
            bad_parent = fake_path_spec.FakePathSpec(location="/image.E01")
            bad_parent.location = bad_location
            with self.assertRaises(errors.PathSpecError):
                ewf_helper.EWFGlobPathSpec(
                    file_system, ewf_path_spec.EWFPathSpec(parent=bad_parent)
                )


if __name__ == "__main__":
    unittest.main()
