#!/usr/bin/env python3
"""Tests for the script to generate the supported formats documentation."""

import os
import unittest

import dfvfs

from utils import export_supported_formats

from tests import test_lib as shared_test_lib


class SupportedFormatsGeneratorTest(shared_test_lib.BaseTestCase):
    """Tests for the generator of the supported formats documentation."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        dependencies_file = os.path.join(
            shared_test_lib.PROJECT_PATH, "dependencies.ini"
        )
        self._generator = export_supported_formats.SupportedFormatsGenerator(
            dependencies_file=dependencies_file
        )

    def testCheckDescriptors(self):
        """Tests the CheckDescriptors function."""
        self.assertEqual(self._generator.CheckDescriptors(), [])

    def testFormatSupportedFormats(self):
        """Tests the FormatSupportedFormats function."""
        lines = self._generator.FormatSupportedFormats().split("\n")

        # The version is ignored since the documentation is only regenerated for
        # a new release.
        self.assertEqual(
            lines.pop(2),
            f"The information below is based of version {dfvfs.__version__:s}",
        )

        documentation_file = os.path.join(
            shared_test_lib.PROJECT_PATH, "docs", "sources", "Supported-formats.md"
        )
        with open(documentation_file, encoding="utf-8") as file_object:
            expected_lines = file_object.read().split("\n")

        expected_lines.pop(2)

        self.assertEqual(lines, expected_lines)


if __name__ == "__main__":
    unittest.main()
