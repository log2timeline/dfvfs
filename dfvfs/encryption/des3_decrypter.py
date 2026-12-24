"""The triple DES decrypter implementation."""

import pyfcrypto

from dfvfs.encryption import decrypter
from dfvfs.encryption import manager
from dfvfs.lib import definitions


class DES3Decrypter(decrypter.BlockCipherDecrypter):
    """Triple DES decrypter using pyfcrypto."""

    ENCRYPTION_METHOD = definitions.ENCRYPTION_METHOD_DES3

    _BLOCK_SIZE = 8

    def __init__(
        self, cipher_mode=None, initialization_vector=None, key=None, **kwargs
    ):
        """Initializes a decrypter.

        Args:
          cipher_mode (Optional[str]): cipher mode.
          initialization_vector (Optional[bytes]): initialization vector.
          key (Optional[bytes]): key.
          kwargs (dict): keyword arguments depending on the decrypter.

        Raises:
          TypeError: when the key or initialization vector type is not
              supported.
          ValueError: when key is not set, the cipher mode is not supported or
              initialization vector not set or not supported.
        """
        super().__init__(
            cipher_mode=cipher_mode,
            initialization_vector=initialization_vector,
            key=key,
            **kwargs,
        )
        self._des3_context = pyfcrypto.des3_context()
        self._des3_context.set_key(key)

    def _DecryptCBC(self, encrypted_data):
        """Decrypts full cipher blocks in CBC mode.

        Args:
          encrypted_data (bytes): block-aligned encrypted data.

        Returns:
          bytes: decrypted data.
        """
        return pyfcrypto.crypt_des3_cbc(
            self._des3_context,
            pyfcrypto.crypt_modes.DECRYPT,
            self._initialization_vector,
            encrypted_data,
        )

    def _DecryptECB(self, encrypted_data):
        """Decrypts full cipher blocks in ECB mode.

        Args:
          encrypted_data (bytes): block-aligned encrypted data.

        Returns:
          bytes: decrypted data.
        """
        return pyfcrypto.crypt_des3_ecb(
            self._des3_context, pyfcrypto.crypt_modes.DECRYPT, encrypted_data
        )


manager.EncryptionManager.RegisterDecrypter(DES3Decrypter)
