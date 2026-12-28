"""The AES decrypter implementation."""

import pycaes

from dfvfs.encryption import decrypter
from dfvfs.encryption import manager
from dfvfs.lib import definitions


class AESDecrypter(decrypter.BlockCipherDecrypter):
    """AES decrypter using pycaes."""

    ENCRYPTION_METHOD = definitions.ENCRYPTION_METHOD_AES

    _BLOCK_SIZE = 16

    _KEY_SIZES = frozenset([16, 24, 32])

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
          ValueError: when key is not set or supported, or the cipher mode is
              not supported.
        """
        super().__init__(
            cipher_mode=cipher_mode,
            initialization_vector=initialization_vector,
            key=key,
            **kwargs,
        )
        self._aes_context = pycaes.context()
        self._aes_context.set_key(pycaes.crypt_modes.DECRYPT, key)

    def _DecryptCBC(self, encrypted_data):
        """Decrypts full cipher blocks in CBC mode.

        Args:
          encrypted_data (bytes): block-aligned encrypted data.

        Returns:
          bytes: decrypted data.
        """
        return pycaes.crypt_cbc(
            self._aes_context,
            pycaes.crypt_modes.DECRYPT,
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
        return pycaes.crypt_ecb(
            self._aes_context, pycaes.crypt_modes.DECRYPT, encrypted_data
        )


manager.EncryptionManager.RegisterDecrypter(AESDecrypter)
