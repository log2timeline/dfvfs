#!/usr/bin/env python3
"""Tests for the SleuthKit (TSK) image helper."""

import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import tsk_image
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class TSKFileSystemImageTest(shared_test_lib.BaseTestCase):
    """Tests for the TSKFileSystemImage class."""

    def testInitializeReadAndClose(self):
        """Tests initializing, reading, getting size, and closing."""
        with self.assertRaises(ValueError):
            tsk_image.TSKFileSystemImage(None)

        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/disk.raw")
        file_object = fake_file_io.FakeFile(
            resolver_context, path_spec, b"0123456789abcdef"
        )
        file_object.Open()

        image = tsk_image.TSKFileSystemImage(file_object, sector_size=512)
        self.assertEqual(image.get_size(), 16)
        self.assertEqual(image.read(4, 6), b"456789")

        for bad_sector_size in (0, -512, True, "512", 1 << 64):
            with self.assertRaises(ValueError):
                tsk_image.TSKFileSystemImage(file_object, sector_size=bad_sector_size)

        image.close()
        with self.assertRaises(OSError):
            image.read(0, 4)
        with self.assertRaises(OSError):
            image.get_size()


if __name__ == "__main__":
    unittest.main()
