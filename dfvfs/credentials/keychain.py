"""The path specification key chain.

The key chain is used to manage credentials for path specifications. For example,
BitLocker Drive Encryption (BDE) encrypted volumes can require a credential (such as a
password) to access the unencrypted data (unlock).
"""

from dfvfs.credentials import manager
from dfvfs.lib import definitions


class KeyChain:
    """Key chain."""

    def __init__(self):
        """Initializes a key chain."""
        super().__init__()
        self._credentials_per_path_spec = {}

    @classmethod
    def _GetPathSpecKey(cls, path_spec):
        """Retrieves a lookup key for a path specification.

        For ENCRYPTED_STREAM path specifications, cipher_mode is itself a
        credential and is excluded from the lookup key across the entire parent
        chain so credentials extracted from a path specification with
        cipher_mode can be looked up by one without cipher_mode.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          tuple: comparable lookup key.
        """
        key = path_spec.GetComparableTuple()
        return cls._NormalizeEncryptedStreamKey(key)

    @classmethod
    def _NormalizeEncryptedStreamKey(cls, key):
        """Normalizes ENCRYPTED_STREAM nodes across a comparable tuple chain.

        Args:
          key (tuple): comparable tuple chain.

        Returns:
          tuple: comparable tuple with cipher_mode normalized to None on
              ENCRYPTED_STREAM nodes.
        """
        normalized = []
        for entry in key:
            if (
                isinstance(entry, tuple)
                and len(entry) == 2
                and entry[0] == definitions.TYPE_INDICATOR_ENCRYPTED_STREAM
                and isinstance(entry[1], tuple)
                and len(entry[1]) == 2
            ):
                normalized.append((entry[0], (None, entry[1][1])))
            else:
                normalized.append(entry)

        return tuple(normalized)

    def DeleteCredential(self, path_spec, identifier):
        """Deletes a specific credential from the key chain.

        Args:
          path_spec (PathSpec): path specification.
          identifier (str): credential identifier.
        """
        key = self._GetPathSpecKey(path_spec)
        credentials = self._credentials_per_path_spec.get(key)
        if not credentials:
            return

        credentials.pop(identifier, None)
        if not credentials:
            self._credentials_per_path_spec.pop(key, None)

    def Empty(self):
        """Empties the key chain."""
        self._credentials_per_path_spec = {}

    def ExtractCredentialsFromPathSpec(self, path_spec):
        """Extracts credentials from a path specification.

        Args:
          path_spec (PathSpec): path specification to extract credentials from.
        """
        credentials = manager.CredentialsManager.GetCredentials(path_spec)
        if not credentials:
            return

        for identifier in credentials.CREDENTIALS:
            value = getattr(path_spec, identifier, None)
            if value is None or (identifier == "cipher_mode" and not value):
                continue

            self.SetCredential(path_spec, identifier, value)

    def GetCredential(self, path_spec, identifier):
        """Retrieves a specific credential from the key chain.

        Args:
          path_spec (PathSpec): path specification.
          identifier (str): credential identifier.

        Returns:
          object: credential or None if the credential for the path specification
              is not set.
        """
        key = self._GetPathSpecKey(path_spec)
        credentials = self._credentials_per_path_spec.get(key, {})
        return credentials.get(identifier)

    def GetCredentials(self, path_spec):
        """Retrieves all credentials for the path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          dict[str,object]: credentials for the path specification.
        """
        key = self._GetPathSpecKey(path_spec)
        return dict(self._credentials_per_path_spec.get(key, {}))

    def SetCredential(self, path_spec, identifier, data):
        """Sets a specific credential for the path specification.

        Args:
          path_spec (PathSpec): path specification.
          identifier (str): credential identifier.
          data (object): credential data.

        Raises:
          KeyError: if the credential is not supported by the path specification
              type.
        """
        supported_credentials = manager.CredentialsManager.GetCredentials(path_spec)

        if not supported_credentials or identifier not in (
            supported_credentials.CREDENTIALS
        ):
            raise KeyError(
                (
                    f"Unsupported credential: {identifier:s} for path specification "
                    f"type: {path_spec.type_indicator:s}"
                )
            )

        key = self._GetPathSpecKey(path_spec)
        credentials = self._credentials_per_path_spec.get(key, {})
        credentials[identifier] = data
        self._credentials_per_path_spec[key] = credentials
