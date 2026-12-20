#!/usr/bin/env python3
"""Tests for function decorators."""

import unittest
import warnings

from dfvfs.lib import decorators

from tests import test_lib as shared_test_lib


class DecoratorsTest(shared_test_lib.BaseTestCase):
    """Tests for function decorators."""

    def testDeprecated(self):
        """Tests the deprecated decorator."""

        @decorators.deprecated
        def _SampleFunction(value):
            """Returns value plus one."""
            return value + 1

        self.assertEqual(_SampleFunction.__name__, "_SampleFunction")
        self.assertEqual(_SampleFunction.__doc__, "Returns value plus one.")

        with warnings.catch_warnings(record=True) as caught:
            result = _SampleFunction(41)

        self.assertEqual(result, 42)
        self.assertEqual(len(caught), 1)
        self.assertIs(caught[0].category, DeprecationWarning)


if __name__ == "__main__":
    unittest.main()
