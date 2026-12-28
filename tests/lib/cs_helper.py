#!/usr/bin/env python3
"""Tests for the helper functions for Core Storage (CS) support."""

import unittest

import pyfvde

from dfvfs.credentials import keychain
from dfvfs.lib import cs_helper
from dfvfs.lib import definitions
from dfvfs.path import cs_path_spec
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib


class TestFVDEVolume:
    """Fake Core Storage volume that records the calls made to it.

    Attributes:
      calls (list[tuple[str, object]]): names and arguments of the calls.
    """

    # pylint: disable=invalid-name

    def __init__(self):
        """Initializes a fake Core Storage volume."""
        super().__init__()
        self.calls = []

    def open_file_object(self, file_object):
        """Opens the volume using a file-like object.

        Args:
          file_object (FileIO): file-like object.
        """
        self.calls.append(("open_file_object", file_object))

    def read_encrypted_root_plist(self, path):
        """Reads the EncryptedRoot.plist.wipekey file.

        Args:
          path (str): path of the EncryptedRoot.plist.wipekey file.
        """
        self.calls.append(("read_encrypted_root_plist", path))


class CSHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the helper functions for Core Storage (CS) support."""

    def testCSOpenVolume(self):
        """Tests the CSOpenVolume function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        path_spec = cs_path_spec.CSPathSpec(parent=test_fake_path_spec)

        test_file_object = object()
        test_key_chain = keychain.KeyChain()

        fvde_volume = TestFVDEVolume()
        cs_helper.CSOpenVolume(fvde_volume, path_spec, test_file_object, test_key_chain)
        self.assertEqual(fvde_volume.calls, [("open_file_object", test_file_object)])

        test_key_chain.SetCredential(
            path_spec, "encrypted_root_plist", "EncryptedRoot.plist.wipekey"
        )

        fvde_volume = TestFVDEVolume()
        cs_helper.CSOpenVolume(fvde_volume, path_spec, test_file_object, test_key_chain)
        self.assertEqual(
            fvde_volume.calls,
            [
                ("read_encrypted_root_plist", "EncryptedRoot.plist.wipekey"),
                ("open_file_object", test_file_object),
            ],
        )

        # Embedded NUL in encrypted_root_plist raises OSError, and in password
        # returns False from CSUnlockLogicalVolume instead of ValueError.
        test_key_chain.SetCredential(path_spec, "encrypted_root_plist", "bad\x00plist")
        with self.assertRaises(OSError):
            cs_helper.CSOpenVolume(
                TestFVDEVolume(), path_spec, test_file_object, test_key_chain
            )

        test_key_chain.SetCredential(path_spec, "password", "bad\x00pass")

        class _LockedLogicalVolume:
            """Minimal locked logical volume stub."""

            def is_locked(self):  # pylint: disable=invalid-name
                """Returns True."""
                return True

        self.assertFalse(
            cs_helper.CSUnlockLogicalVolume(
                _LockedLogicalVolume(), path_spec, test_key_chain
            )
        )

    def testCSOpenVolumeOnCS(self):
        """Tests the CSOpenVolume function on a Core Storage image."""
        resolver_context = context.Context()

        test_path = self._GetTestFilePath(["fvdetest.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_qcow_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=test_os_path_spec
        )
        test_gpt_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/p1", parent=test_qcow_path_spec
        )
        test_cs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CS, parent=test_gpt_path_spec
        )

        file_object = resolver.Resolver.OpenFileObject(
            test_gpt_path_spec, resolver_context=resolver_context
        )

        fvde_volume = pyfvde.volume()
        try:
            cs_helper.CSOpenVolume(
                fvde_volume, test_cs_path_spec, file_object, keychain.KeyChain()
            )
            fvde_volume.open_physical_volume_files_as_file_objects([file_object])

            fvde_volume_group = fvde_volume.get_volume_group()
            self.assertEqual(fvde_volume_group.number_of_logical_volumes, 1)

        finally:
            fvde_volume.close()
            resolver_context.Empty()

    def testCSPathSpecGetVolumeIndex(self):
        """Tests the CSPathSpecGetVolumeIndex function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")

        path_spec = cs_path_spec.CSPathSpec(parent=test_fake_path_spec)

        self.assertIsNotNone(path_spec)

        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        self.assertIsNone(volume_index)

        path_spec = cs_path_spec.CSPathSpec(location="/cs2", parent=test_fake_path_spec)

        self.assertIsNotNone(path_spec)

        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = cs_path_spec.CSPathSpec(volume_index=1, parent=test_fake_path_spec)

        self.assertIsNotNone(path_spec)

        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = cs_path_spec.CSPathSpec(
            location="/cs2", volume_index=1, parent=test_fake_path_spec
        )

        self.assertIsNotNone(path_spec)

        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        self.assertEqual(volume_index, 1)

        path_spec = cs_path_spec.CSPathSpec(location="/cs", parent=test_fake_path_spec)

        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        self.assertIsNone(volume_index)

    def testCSUnlockLogicalVolume(self):
        """Tests the CSUnlockLogicalVolume function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        path_spec = cs_path_spec.CSPathSpec(volume_index=0, parent=test_fake_path_spec)

        class _FakeLogicalVolume:
            """Fake pyfvde logical volume."""

            # pylint: disable=invalid-name

            def __init__(self, locked=True, unlock_succeeds=True):
                self._locked = locked
                self._unlock_succeeds = unlock_succeeds
                self.calls = []

            def is_locked(self):
                """Returns lock state."""
                return self._locked

            def set_password(self, password):
                """Records password."""
                self.calls.append(("set_password", password))

            def set_recovery_password(self, password):
                """Records recovery password."""
                self.calls.append(("set_recovery_password", password))

            def unlock(self):
                """Simulates unlock."""
                self.calls.append(("unlock", None))
                if self._unlock_succeeds:
                    self._locked = False
                return self._unlock_succeeds

        # Already unlocked volume returns True without calling unlock.
        unlocked_volume = _FakeLogicalVolume(locked=False)
        self.assertTrue(
            cs_helper.CSUnlockLogicalVolume(
                unlocked_volume, path_spec, keychain.KeyChain()
            )
        )
        self.assertEqual(unlocked_volume.calls, [])

        # Locked volume with password credential unlocks cleanly.
        key_chain = keychain.KeyChain()
        key_chain.SetCredential(path_spec, "password", "secret")
        locked_volume = _FakeLogicalVolume(locked=True, unlock_succeeds=True)
        self.assertTrue(
            cs_helper.CSUnlockLogicalVolume(locked_volume, path_spec, key_chain)
        )
        self.assertEqual(
            locked_volume.calls, [("set_password", "secret"), ("unlock", None)]
        )

        # Locked volume with recovery password credential unlocks cleanly.
        recovery_key_chain = keychain.KeyChain()
        recovery_key_chain.SetCredential(path_spec, "recovery_password", "ABCD-1234")
        recovery_volume = _FakeLogicalVolume(locked=True, unlock_succeeds=True)
        self.assertTrue(
            cs_helper.CSUnlockLogicalVolume(
                recovery_volume, path_spec, recovery_key_chain
            )
        )
        self.assertEqual(
            recovery_volume.calls,
            [("set_recovery_password", "ABCD-1234"), ("unlock", None)],
        )

        # Locked volume without credentials returns False.
        no_cred_volume = _FakeLogicalVolume(locked=True, unlock_succeeds=False)
        self.assertFalse(
            cs_helper.CSUnlockLogicalVolume(
                no_cred_volume, path_spec, keychain.KeyChain()
            )
        )


if __name__ == "__main__":
    unittest.main()
