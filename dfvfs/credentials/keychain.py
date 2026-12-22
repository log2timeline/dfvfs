"""The path specification key chain.

The key chain is used to manage credentials for path specifications. For example,
BitLocker Drive Encryption (BDE) encrypted volumes can require a credential (such as a
password) to access the unencrypted data (unlock).
"""

from dfvfs.credentials import manager


class KeyChain:
    """Key chain."""

    def __init__(self):
        """Initializes a key chain."""
        super().__init__()
        self._credentials_per_path_spec = {}

    def DeleteCredential(self, path_spec, identifier):
        """Deletes a specific credential from the key chain.

        Args:
          path_spec (PathSpec): path specification.
          identifier (str): credential identifier.
        """
        key = path_spec.GetComparableTuple()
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
            if value is None:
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
        key = path_spec.GetComparableTuple()
        credentials = self._credentials_per_path_spec.get(key, {})
        return credentials.get(identifier)

    def GetCredentials(self, path_spec):
        """Retrieves all credentials for the path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          dict[str,object]: credentials for the path specification.
        """
        key = path_spec.GetComparableTuple()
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

        key = path_spec.GetComparableTuple()
        credentials = self._credentials_per_path_spec.get(key, {})
        credentials[identifier] = data
        self._credentials_per_path_spec[key] = credentials
