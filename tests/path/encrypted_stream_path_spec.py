#!/usr/bin/env python3
"""Tests for the encrypted stream path specification implementation."""

import unittest

from dfvfs.lib import definitions
from dfvfs.path import encrypted_stream_path_spec

from tests.path import test_lib


class EncryptedStreamPathSpecTest(test_lib.PathSpecTestCase):
    """Tests for the encrypted stream path specification implementation."""

    def testInitialize(self):
        """Tests the path specification initialization."""
        path_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=b"0123456789abcdef",
            key=b"0123456789abcdef",
            parent=self._path_spec,
        )
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.cipher_mode, definitions.ENCRYPTION_MODE_CBC)
        self.assertEqual(path_spec.encryption_method, definitions.ENCRYPTION_METHOD_AES)

        with self.assertRaises(ValueError):
            encrypted_stream_path_spec.EncryptedStreamPathSpec(
                encryption_method=definitions.ENCRYPTION_METHOD_AES, parent=None
            )

        with self.assertRaises(ValueError):
            encrypted_stream_path_spec.EncryptedStreamPathSpec(
                encryption_method=None, parent=self._path_spec
            )

        with self.assertRaises(ValueError):
            encrypted_stream_path_spec.EncryptedStreamPathSpec(
                encryption_method=definitions.ENCRYPTION_METHOD_AES,
                parent=self._path_spec,
                bogus="BOGUS",
            )

    def testComparableAndOwnKey(self):
        """Tests comparable, cipher_mode normalization, and key collisions."""
        path_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            parent=self._path_spec,
        )
        expected_comparable = "\n".join(
            [
                "type: TEST",
                "type: ENCRYPTED_STREAM, cipher_mode: cbc, encryption_method: aes",
                "",
            ]
        )
        self.assertEqual(path_spec.comparable, expected_comparable)

        # Credentials (key and initialization_vector) are omitted from comparable.
        cred_path_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=b"\x54\x68\x69\x73\x20\x69\x73\x20\x49\x56\x2e",
            key=b"\x54\x68\x69\x73\x20\x69\x73\x20\x6b\x65\x79\x2e",
            parent=self._path_spec,
        )
        self.assertEqual(cred_path_spec.comparable, expected_comparable)
        self.assertNotIn("key:", cred_path_spec.comparable)
        self.assertNotIn("initialization_vector:", cred_path_spec.comparable)

        # Empty cipher_mode normalizes to None in GetOwnComparableKey.
        none_mode_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode=None,
            encryption_method=definitions.ENCRYPTION_METHOD_RC4,
            parent=self._path_spec,
        )
        empty_mode_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode="",
            encryption_method=definitions.ENCRYPTION_METHOD_RC4,
            parent=self._path_spec,
        )
        self.assertEqual(none_mode_spec, empty_mode_spec)
        self.assertEqual(hash(none_mode_spec), hash(empty_mode_spec))

        # Delimiter-like values in cipher_mode vs encryption_method do not collide.
        spec_1 = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode="a",
            encryption_method="b, encryption_method: c",
            parent=self._path_spec,
        )
        spec_2 = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode="a, encryption_method: b",
            encryption_method="c",
            parent=self._path_spec,
        )
        self.assertNotEqual(spec_1, spec_2)
        self.assertNotEqual(spec_1.GetOwnComparableKey(), spec_2.GetOwnComparableKey())


if __name__ == "__main__":
    unittest.main()
