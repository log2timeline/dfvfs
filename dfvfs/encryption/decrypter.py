"""The decrypter interface."""

import abc

from dfvfs.lib import definitions


class Decrypter:
    """Decrypter interface."""

    def __init__(self, **kwargs):
        """Initializes a decrypter.

        Args:
          kwargs (dict): keyword arguments depending on the decrypter.

        Raises:
          ValueError: when there are unused keyword arguments.
        """
        if kwargs:
            keyword_arguments = ", ".join(kwargs)
            raise ValueError(f"Unused keyword arguments: {keyword_arguments:s}.")

        super().__init__()

    # pylint: disable=redundant-returns-doc
    @abc.abstractmethod
    def Decrypt(self, encrypted_data, finalize=False):
        """Decrypts the encrypted data.

        Args:
          encrypted_data (bytes): encrypted data.
          finalize (Optional[bool]): True if the end of data has been reached and
              the cipher context should be finalized.

        Returns:
          tuple[bytes, bytes]: decrypted data and remaining encrypted data.
        """

    # pylint: disable=redundant-returns-doc,unused-argument
    def GetDecryptedSize(self, encrypted_size):
        """Determines the decrypted byte size for an encrypted stream size.

        Args:
          encrypted_size (int): size of the encrypted stream in bytes.

        Returns:
          int: decrypted stream size in bytes, or None if it cannot be
              determined without decrypting the stream.
        """
        return None


class BlockCipherDecrypter(Decrypter):
    """Base decrypter for block ciphers supporting CBC and ECB modes."""

    _BLOCK_SIZE = 0

    _ENCRYPTION_MODES = frozenset(
        [definitions.ENCRYPTION_MODE_CBC, definitions.ENCRYPTION_MODE_ECB]
    )

    _KEY_SIZES = None

    def __init__(
        self, cipher_mode=None, initialization_vector=None, key=None, **kwargs
    ):
        """Initializes a block cipher decrypter.

        Args:
          cipher_mode (Optional[str]): cipher mode.
          initialization_vector (Optional[bytes]): initialization vector.
          key (Optional[bytes]): key.
          kwargs (dict): keyword arguments depending on the decrypter.

        Raises:
          TypeError: when the key or initialization vector type is not
              supported.
          ValueError: when key, cipher mode, or initialization vector is not
              set or supported.
        """
        if not key:
            raise ValueError("Missing key.")

        if not isinstance(key, bytes):
            raise TypeError("Unsupported key type.")

        if self._KEY_SIZES and len(key) not in self._KEY_SIZES:
            raise ValueError("Unsupported key size.")

        if cipher_mode not in self._ENCRYPTION_MODES:
            raise ValueError(f"Unsupported cipher mode: {cipher_mode!s}")

        if cipher_mode != definitions.ENCRYPTION_MODE_ECB and not initialization_vector:
            raise ValueError("Missing initialization vector.")

        if initialization_vector and not isinstance(initialization_vector, bytes):
            raise TypeError("Unsupported initialization vector type.")

        if initialization_vector and len(initialization_vector) != self._BLOCK_SIZE:
            raise ValueError("Unsupported initialization vector size.")

        super().__init__(**kwargs)
        self._cipher_mode = cipher_mode
        self._initialization_vector = initialization_vector

    # pylint: disable=redundant-returns-doc

    @abc.abstractmethod
    def _DecryptCBC(self, encrypted_data):
        """Decrypts full cipher blocks in CBC mode.

        Args:
          encrypted_data (bytes): block-aligned encrypted data.

        Returns:
          bytes: decrypted data.
        """

    @abc.abstractmethod
    def _DecryptECB(self, encrypted_data):
        """Decrypts full cipher blocks in ECB mode.

        Args:
          encrypted_data (bytes): block-aligned encrypted data.

        Returns:
          bytes: decrypted data.
        """

    # pylint: enable=redundant-returns-doc

    def Decrypt(self, encrypted_data, finalize=False):
        """Decrypts the encrypted data.

        Args:
          encrypted_data (bytes): encrypted data.
          finalize (Optional[bool]): True if the end of data has been reached and
              the cipher context should be finalized.

        Returns:
          tuple[bytes, bytes]: decrypted data and remaining encrypted data.
        """
        encrypted_data_size = len(encrypted_data)
        _, block_offset = divmod(encrypted_data_size, self._BLOCK_SIZE)

        full_blocks_size = encrypted_data_size - block_offset
        if finalize or block_offset == 0:
            remaining_encrypted_data = b""
        else:
            remaining_encrypted_data = encrypted_data[full_blocks_size:]

        full_blocks = encrypted_data[:full_blocks_size]
        decrypted_data = b""
        if full_blocks:
            if self._cipher_mode == definitions.ENCRYPTION_MODE_CBC:
                decrypted_data = self._DecryptCBC(full_blocks)
                self._initialization_vector = full_blocks[-self._BLOCK_SIZE :]

            elif self._cipher_mode == definitions.ENCRYPTION_MODE_ECB:
                decrypted_data = self._DecryptECB(full_blocks)

        return decrypted_data, remaining_encrypted_data

    def GetDecryptedSize(self, encrypted_size):
        """Determines the decrypted byte size for an encrypted stream size.

        Args:
          encrypted_size (int): size of the encrypted stream in bytes.

        Returns:
          int: decrypted stream size in bytes.
        """
        return (encrypted_size // self._BLOCK_SIZE) * self._BLOCK_SIZE
