"""The encrypted stream file-like object implementation."""

from dfvfs.encryption import manager as encryption_manager
from dfvfs.file_io import stream_io
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class EncryptedStream(stream_io.TransformStream):
    """File input/output (IO) object of an encrypted stream."""

    # The size of the encrypted data buffer.
    _ENCRYPTED_DATA_BUFFER_SIZE = 8 * 1024 * 1024

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._encryption_method = None

    def _GetBufferSize(self):
        """Retrieves the encrypted data read buffer size.

        Returns:
          int: buffer size in bytes.
        """
        return self._ENCRYPTED_DATA_BUFFER_SIZE

    def _GetStreamSize(self):
        """Determines the total size of the decrypted output stream.

        Returns:
          int: output stream size in bytes.
        """
        transformer = self._GetTransformer()
        parent_size = self._file_object.get_size()
        decrypted_size = transformer.GetDecryptedSize(parent_size)
        if decrypted_size is not None:
            return decrypted_size

        return super()._GetStreamSize()

    def _GetTransformer(self):
        """Retrieves a decrypter.

        Returns:
          Decrypter: decrypter.

        Raises:
          OSError: if the decrypter cannot be initialized.
        """
        credentials = resolver.Resolver.key_chain.GetCredentials(self._path_spec)
        for identifier in ("cipher_mode", "initialization_vector", "key"):
            value = getattr(self._path_spec, identifier, None)
            if value:
                credentials[identifier] = value

        try:
            decrypter = encryption_manager.EncryptionManager.GetDecrypter(
                self._encryption_method, **credentials
            )
        except (TypeError, ValueError) as exception:
            raise OSError(exception)

        if not decrypter:
            raise OSError(
                f"Unsupported encryption method: {self._encryption_method!s}."
            )

        return decrypter

    def _Open(self):
        """Opens the file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        encryption_method = getattr(self._path_spec, "encryption_method", None)

        if encryption_method is None:
            raise errors.PathSpecError("Path specification missing encryption method.")

        if not encryption_manager.EncryptionManager.HasDecrypter(encryption_method):
            raise errors.PathSpecError(
                f"Unsupported encryption method: {encryption_method!s}."
            )

        self._encryption_method = encryption_method
        self._file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

    def _ShouldFinalizeOnEOF(self):
        """Determines if _TransformData should be called with finalize=True at EOF.

        Returns:
          bool: True since decrypters finalize on end of input.
        """
        return True

    def _TransformData(self, input_data, finalize=False):
        """Decrypts a chunk of encrypted bytes.

        Args:
          input_data (bytes): encrypted bytes.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: decrypted bytes and remaining encrypted bytes.
        """
        if not input_data:
            return b"", b""

        return self._transformer.Decrypt(input_data, finalize=finalize)

    def SetDecryptedStreamSize(self, decrypted_stream_size):
        """Sets the decrypted stream size.

        This function is used to set the decrypted stream size if it can be
        determined separately.

        Args:
          decrypted_stream_size (int): size of the decrypted stream in bytes.

        Raises:
          OSError: if the file-like object is already open.
          ValueError: if the decrypted stream size is invalid.
        """
        if self._is_open:
            raise OSError("Already open.")

        if decrypted_stream_size < 0:
            raise ValueError(
                (
                    f"Invalid decrypted stream size: {decrypted_stream_size:d} value "
                    f"out of bounds."
                )
            )

        self._stream_size = decrypted_stream_size
