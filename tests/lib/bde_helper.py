#!/usr/bin/env python3
"""Tests for the BDE helper functions."""

import unittest

from dfvfs.credentials import keychain
from dfvfs.lib import bde_helper
from dfvfs.path import bde_path_spec
from dfvfs.path import fake_path_spec

from tests import test_lib as shared_test_lib


class _FakeBDEVolume:
    """Fake pybde volume for testing credential handling."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the pybde volume interface.
    # pylint: disable=invalid-name

    def __init__(self, locked=True, unlock_result=True):
        self._locked = locked
        self._unlock_result = unlock_result
        self.opened_file_object = None
        self.password = None
        self.recovery_password = None
        self.startup_key = None

    def is_locked(self):
        """Returns whether the volume is locked."""
        return self._locked

    def set_password(self, password):
        """Sets password."""
        self.password = password

    def set_recovery_password(self, recovery_password):
        """Sets recovery password."""
        self.recovery_password = recovery_password

    def read_startup_key(self, startup_key):
        """Reads startup key."""
        self.startup_key = startup_key

    def open_file_object(self, file_object):
        """Opens file object."""
        self.opened_file_object = file_object

    def unlock(self):
        """Attempts to unlock."""
        return self._unlock_result


class BDEHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the BDE helper functions."""

    def testBDEOpenAndUnlockVolume(self):
        """Tests BDEOpenVolume and BDEUnlockVolume with all credential types."""
        path_spec = bde_path_spec.BDEPathSpec(
            parent=fake_path_spec.FakePathSpec(location="/bde")
        )
        key_chain = keychain.KeyChain()
        key_chain.SetCredential(path_spec, "password", "pass")
        key_chain.SetCredential(path_spec, "recovery_password", "recov")
        key_chain.SetCredential(path_spec, "startup_key", "keyfile")

        volume = _FakeBDEVolume(locked=True, unlock_result=True)
        sentinel_file = object()
        bde_helper.BDEOpenVolume(volume, path_spec, sentinel_file, key_chain)
        self.assertEqual(volume.password, "pass")
        self.assertEqual(volume.recovery_password, "recov")
        self.assertEqual(volume.startup_key, "keyfile")
        self.assertIs(volume.opened_file_object, sentinel_file)

        volume2 = _FakeBDEVolume(locked=True, unlock_result=True)
        self.assertTrue(bde_helper.BDEUnlockVolume(volume2, path_spec, key_chain))
        self.assertEqual(volume2.password, "pass")
        self.assertEqual(volume2.recovery_password, "recov")
        self.assertEqual(volume2.startup_key, "keyfile")

        # Embedded NUL credentials raise OSError on open and return False on unlock.
        for cred_name in ("password", "recovery_password", "startup_key"):
            bad_kc = keychain.KeyChain()
            bad_kc.SetCredential(path_spec, cred_name, "bad\x00value")
            with self.assertRaises(OSError):
                bde_helper.BDEOpenVolume(
                    _FakeBDEVolume(), path_spec, sentinel_file, bad_kc
                )
            self.assertFalse(
                bde_helper.BDEUnlockVolume(_FakeBDEVolume(), path_spec, bad_kc)
            )

        # Missing startup_key or OSError during unlock returns False.
        class _FailStartupKeyVolume(_FakeBDEVolume):
            """Fake volume whose read_startup_key raises OSError."""

            def read_startup_key(self, startup_key):
                """Raises OSError."""
                raise OSError("missing key")

        self.assertFalse(
            bde_helper.BDEUnlockVolume(_FailStartupKeyVolume(), path_spec, key_chain)
        )


if __name__ == "__main__":
    unittest.main()
