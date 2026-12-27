#!/usr/bin/env python3
"""Tests for the Core Storage (CS) directory implementation."""

import types
import unittest

from dfvfs.path import cs_path_spec
from dfvfs.path import fake_path_spec
from dfvfs.vfs import cs_directory

from tests import test_lib as shared_test_lib


class CSDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests for the Core Storage directory."""

    def testEntriesGenerator(self):
        """Tests that root directory forwards inline credentials to child specs."""
        parent_spec = fake_path_spec.FakePathSpec(location="/disk.raw")
        root_spec = cs_path_spec.CSPathSpec(
            encrypted_root_plist="/root.plist",
            location="/",
            parent=parent_spec,
            password="secret",
            recovery_password="recovery-key",
        )
        fake_file_system = types.SimpleNamespace(
            LOCATION_ROOT="/",
            GetFVDEVolumeGroup=lambda: types.SimpleNamespace(
                number_of_logical_volumes=2
            ),
        )

        root_directory = cs_directory.CSDirectory(fake_file_system, root_spec)
        entries = list(root_directory.entries)
        self.assertEqual(len(entries), 2)
        for index, entry_spec in enumerate(entries):
            self.assertEqual(entry_spec.location, f"/cs{index + 1:d}")
            self.assertEqual(entry_spec.volume_index, index)
            self.assertEqual(entry_spec.parent, parent_spec)
            self.assertEqual(entry_spec.encrypted_root_plist, "/root.plist")
            self.assertEqual(entry_spec.password, "secret")
            self.assertEqual(entry_spec.recovery_password, "recovery-key")

        # Non-root volume entry yields no directory entries.
        volume_spec = cs_path_spec.CSPathSpec(
            location="/cs1",
            parent=parent_spec,
            volume_index=0,
        )
        volume_directory = cs_directory.CSDirectory(fake_file_system, volume_spec)
        self.assertEqual(list(volume_directory.entries), [])


if __name__ == "__main__":
    unittest.main()
