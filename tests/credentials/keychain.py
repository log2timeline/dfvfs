#!/usr/bin/env python3
"""Tests for the key chain."""

import unittest

from dfvfs.credentials import keychain
from dfvfs.lib import definitions
from dfvfs.path import factory

from tests import test_lib as shared_test_lib


class KeychainTest(shared_test_lib.BaseTestCase):
    """Tests the key chain."""

    # TODO: add tests for Empty
    # TODO: add tests for ExtractCredentialsFromPathSpec

    def testCredentialGetSet(self):
        """Tests the GetCredential and SetCredential functions."""
        test_keychain = keychain.KeyChain()

        fake_path_spec = factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_FAKE, location="/test"
        )
        bde_path_spec = factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=fake_path_spec
        )

        with self.assertRaises(KeyError):
            test_keychain.SetCredential(fake_path_spec, "password", "TEST")

        # Extracting credentials from a path spec without registered
        # credentials is a no-op instead of raising AttributeError.
        test_keychain.ExtractCredentialsFromPathSpec(fake_path_spec)

        test_keychain.SetCredential(bde_path_spec, "password", "TEST")

        credential = test_keychain.GetCredential(fake_path_spec, "password")
        self.assertIsNone(credential)

        credential = test_keychain.GetCredential(bde_path_spec, "password")
        self.assertEqual(credential, "TEST")

        credentials = test_keychain.GetCredentials(bde_path_spec)
        self.assertEqual(credentials, {"password": "TEST"})

        # GetCredentials returns a copy; mutating it does not alter the keychain.
        credentials["password"] = "MUTATED"
        self.assertEqual(test_keychain.GetCredential(bde_path_spec, "password"), "TEST")

        # Extracting credentials from a path spec with password matches a
        # credential-free path spec for the same volume.
        bde_with_password = factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            parent=fake_path_spec,
            password="SECRET",
        )
        self.assertNotIn("SECRET", bde_with_password.comparable)
        test_keychain.Empty()
        test_keychain.ExtractCredentialsFromPathSpec(bde_with_password)
        self.assertEqual(
            test_keychain.GetCredential(bde_path_spec, "password"), "SECRET"
        )

        # DeleteCredential removes only the specified credential.
        test_keychain.DeleteCredential(bde_path_spec, "password")
        self.assertIsNone(test_keychain.GetCredential(bde_path_spec, "password"))
        test_keychain.DeleteCredential(bde_path_spec, "password")


if __name__ == "__main__":
    unittest.main()
