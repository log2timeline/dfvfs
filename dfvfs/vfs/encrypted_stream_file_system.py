"""The encrypted stream file system implementation."""

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import encrypted_stream_path_spec
from dfvfs.vfs import encrypted_stream_file_entry
from dfvfs.vfs import root_only_file_system


class EncryptedStreamFileSystem(root_only_file_system.RootOnlyFileSystem):
    """Encrypted stream file system."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ENCRYPTED_STREAM

    _FILE_ENTRY_CLASS = encrypted_stream_file_entry.EncryptedStreamFileEntry

    def __init__(self, resolver_context, path_spec):
        """Initializes an encrypted file system.

        Args:
          resolver_context (Context): a resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._cipher_mode = None
        self._encryption_method = None
        self._initialization_vector = None
        self._key = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._cipher_mode = None
        self._encryption_method = None
        self._initialization_vector = None
        self._key = None

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        encryption_method = getattr(self._path_spec, "encryption_method", None)
        if not encryption_method:
            raise errors.PathSpecError(
                "Unsupported path specification without encryption method."
            )

        self._cipher_mode = getattr(self._path_spec, "cipher_mode", None)
        self._encryption_method = encryption_method
        self._initialization_vector = getattr(
            self._path_spec, "initialization_vector", None
        )
        self._key = getattr(self._path_spec, "key", None)

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          EncryptedStreamFileEntry: a file entry or None if not available.
        """
        path_spec = encrypted_stream_path_spec.EncryptedStreamPathSpec(
            cipher_mode=self._cipher_mode,
            encryption_method=self._encryption_method,
            initialization_vector=self._initialization_vector,
            key=self._key,
            parent=self._path_spec.parent,
        )
        return self.GetFileEntryByPathSpec(path_spec)
