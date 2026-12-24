#!/usr/bin/env python3
"""Tests for the LUKSDE helper functions."""

import unittest

from dfvfs.credentials import keychain
from dfvfs.lib import definitions
from dfvfs.lib import luksde_helper
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec

from tests import test_lib as shared_test_lib


class _FakeLUKSDEVolume:
    """Fake pyluksde volume for testing."""

    # pylint: disable=invalid-name

    def __init__(self, locked=True, unlock_result=True):
        """Initializes a fake LUKSDE volume."""
        self._locked = locked
        self._unlock_result = unlock_result
        self.opened_file_object = None
        self.password = None

    def is_locked(self):
        """Determines if the volume is locked."""
        return self._locked

    def open_file_object(self, file_object):
        """Records the opened file object."""
        self.opened_file_object = file_object

    def set_password(self, password):
        """Records the password."""
        self.password = password

    def unlock(self):
        """Attempts to unlock the volume."""
        if self._unlock_result:
            self._locked = False
        return self._unlock_result


class LUKSDEHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the LUKSDE helper functions."""

    def testLUKSDEOpenAndUnlockVolume(self):
        """Tests the LUKSDEOpenVolume and LUKSDEUnlockVolume functions."""
        parent = fake_path_spec.FakePathSpec(location="/luks.raw")
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LUKSDE, parent=parent
        )
        key_chain = keychain.KeyChain()
        key_chain.SetCredential(path_spec, "password", "secret")

        volume = _FakeLUKSDEVolume(locked=True, unlock_result=True)
        sentinel = object()
        luksde_helper.LUKSDEOpenVolume(volume, path_spec, sentinel, key_chain)
        self.assertIs(volume.opened_file_object, sentinel)
        self.assertEqual(volume.password, "secret")

        volume = _FakeLUKSDEVolume(locked=True, unlock_result=True)
        self.assertTrue(luksde_helper.LUKSDEUnlockVolume(volume, path_spec, key_chain))
        self.assertEqual(volume.password, "secret")

        volume = _FakeLUKSDEVolume(locked=True, unlock_result=False)
        self.assertFalse(luksde_helper.LUKSDEUnlockVolume(volume, path_spec, key_chain))

        volume = _FakeLUKSDEVolume(locked=False, unlock_result=False)
        self.assertTrue(luksde_helper.LUKSDEUnlockVolume(volume, path_spec, key_chain))

        # Embedded NUL in password raises OSError on open and returns False on unlock.
        key_chain.SetCredential(path_spec, "password", "bad\x00pass")
        with self.assertRaises(OSError):
            luksde_helper.LUKSDEOpenVolume(
                _FakeLUKSDEVolume(), path_spec, sentinel, key_chain
            )
        self.assertFalse(
            luksde_helper.LUKSDEUnlockVolume(
                _FakeLUKSDEVolume(locked=True, unlock_result=True), path_spec, key_chain
            )
        )


if __name__ == "__main__":
    unittest.main()
