#!/usr/bin/env python3
"""Tests for the script to generate the supported formats documentation."""

import os
import unittest

from utils import export_supported_formats

from tests import test_lib as shared_test_lib


class SupportedFormatsGeneratorTest(shared_test_lib.BaseTestCase):
    """Tests for the generator of the supported formats documentation."""

    def testCheckDescriptors(self):
        """Tests the CheckDescriptors function."""
        dependencies_file = os.path.join(
            shared_test_lib.PROJECT_PATH, "dependencies.ini"
        )
        generator = export_supported_formats.SupportedFormatsGenerator(
            dependencies_file=dependencies_file
        )
        self.assertEqual(generator.CheckDescriptors(), [])


if __name__ == "__main__":
    unittest.main()
