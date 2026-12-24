#!/usr/bin/env python3
"""Tests for the AES decrypter object."""

import unittest

from dfvfs.encryption import aes_decrypter
from dfvfs.lib import definitions
from dfvfs.lib import errors

from tests.encryption import test_lib


class AESDecrypterTestCase(test_lib.DecrypterTestCase):
    """Tests for the AES decrypter object."""

    _AES_INITIALIZATION_VECTOR = b"This is an IV456"
    _AES_KEY = b"This is a key123"

    def testInitialization(self):
        """Tests the initialization method."""
        # Test missing initialization vector with valid block cipher mode.
        try:
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_ECB, key=self._AES_KEY
            )
        except errors.BackEndError:
            raise unittest.SkipTest("missing cryptography AES support")

        # Test missing arguments.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter()

        # Test unsupported block cipher mode.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter(cipher_mode="bogus", key=self._AES_KEY)

        # Test missing initialization vector.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_CBC, key=self._AES_KEY
            )

        # Test incorrect key size.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_ECB, key=b"Wrong key size."
            )

        # Test incorrect initialization vector type.
        with self.assertRaises(TypeError):
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_CBC,
                initialization_vector="Wrong IV type",
                key=self._AES_KEY,
            )

        # Test incorrect initialization vector size.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_CBC,
                initialization_vector=b"Wrong IV size",
                key=self._AES_KEY,
            )

    def testDecrypt(self):
        """Tests the Decrypt method."""
        try:
            decrypter = aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_CBC,
                initialization_vector=self._AES_INITIALIZATION_VECTOR,
                key=self._AES_KEY,
            )
        except errors.BackEndError:
            raise unittest.SkipTest("missing cryptography AES support")

        # Test full decryption.
        expected_decrypted_data = b"This is secret encrypted text!!!"

        decrypted_data, remaining_encrypted_data = decrypter.Decrypt(
            b"2|\x7f\xd7\xff\xbay\xf9\x95?\x81\xc7\xaafV\xceB\x01\xdb8E7\xfe"
            b"\x92j\xf0\x1d(\xb9\x9f\xad\x13",
            finalize=True,
        )

        self.assertEqual(decrypted_data, expected_decrypted_data)
        self.assertEqual(remaining_encrypted_data, b"")

        # Reset decrypter.
        try:
            decrypter = aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_CBC,
                initialization_vector=self._AES_INITIALIZATION_VECTOR,
                key=self._AES_KEY,
            )
        except errors.BackEndError:
            raise unittest.SkipTest("missing cryptography AES support")

        # Test partial decryption.
        partial_encrypted_data = (
            b"2|\x7f\xd7\xff\xbay\xf9\x95?\x81\xc7\xaafV\xceB\x01\xdb8E7\xfe"
        )

        decrypted_data, remaining_encrypted_data = decrypter.Decrypt(
            partial_encrypted_data
        )
        self.assertEqual(decrypted_data, b"This is secret e")
        self.assertEqual(remaining_encrypted_data, b"B\x01\xdb8E7\xfe")

        # Test partial block with finalize=True and ECB mode.
        ecb_decrypter = aes_decrypter.AESDecrypter(
            cipher_mode=definitions.ENCRYPTION_MODE_ECB, key=self._AES_KEY
        )
        decrypted_ecb, remaining_ecb = ecb_decrypter.Decrypt(
            b"\x00" * 10, finalize=True
        )
        self.assertEqual(remaining_ecb, b"")
        self.assertEqual(decrypted_ecb, b"")

        # Short chunk (< block size) in CBC mode must preserve IV for next call.
        cbc_decrypter = aes_decrypter.AESDecrypter(
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            initialization_vector=self._AES_INITIALIZATION_VECTOR,
            key=self._AES_KEY,
        )
        full_ciphertext = (
            b"2|\x7f\xd7\xff\xbay\xf9\x95?\x81\xc7\xaafV\xceB\x01\xdb8E7\xfe"
            b"\x92j\xf0\x1d(\xb9\x9f\xad\x13"
        )
        decrypted_1, remaining_1 = cbc_decrypter.Decrypt(full_ciphertext[:5])
        self.assertEqual(decrypted_1, b"")
        self.assertEqual(remaining_1, full_ciphertext[:5])

        decrypted_2, remaining_2 = cbc_decrypter.Decrypt(
            remaining_1 + full_ciphertext[5:], finalize=True
        )
        self.assertEqual(decrypted_2, expected_decrypted_data)
        self.assertEqual(remaining_2, b"")

        # Unsupported keyword arguments raise ValueError.
        with self.assertRaises(ValueError):
            aes_decrypter.AESDecrypter(
                cipher_mode=definitions.ENCRYPTION_MODE_ECB,
                key=self._AES_KEY,
                unsupported="value",
            )


if __name__ == "__main__":
    unittest.main()
