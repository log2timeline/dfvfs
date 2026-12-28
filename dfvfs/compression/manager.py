"""The compression manager."""


class CompressionManager:
    """Compression manager."""

    _decompressors = {}

    @classmethod
    def DeregisterDecompressor(cls, decompressor):
        """Deregisters a decompressor for a specific compression method.

        Args:
          decompressor (type): decompressor class.

        Raises:
          KeyError: if the corresponding decompressor is not set.
        """
        compression_method = decompressor.COMPRESSION_METHOD.lower()
        if compression_method not in cls._decompressors:
            raise KeyError(
                (
                    f"Decompressor for compression method: "
                    f"{decompressor.COMPRESSION_METHOD:s} not set."
                )
            )

        del cls._decompressors[compression_method]

    @classmethod
    def GetDecompressor(cls, compression_method):
        """Retrieves the decompressor object for a specific compression method.

        Args:
          compression_method (str): compression method identifier.

        Returns:
          Decompressor: decompressor or None if the compression method does
              not exists.
        """
        if not isinstance(compression_method, str):
            return None

        compression_method = compression_method.lower()
        decompressor = cls._decompressors.get(compression_method)
        if not decompressor:
            return None

        return decompressor()

    @classmethod
    def HasDecompressor(cls, compression_method):
        """Determines if a decompressor is registered for the compression method.

        Args:
          compression_method (str): compression method identifier.

        Returns:
          bool: True if a decompressor is registered, False otherwise.
        """
        return (
            isinstance(compression_method, str)
            and compression_method.lower() in cls._decompressors
        )

    @classmethod
    def RegisterDecompressor(cls, decompressor):
        """Registers a decompressor for a specific compression method.

        Args:
          decompressor (type): decompressor class.

        Raises:
          KeyError: if the corresponding decompressor is already set.
        """
        compression_method = decompressor.COMPRESSION_METHOD.lower()
        if compression_method in cls._decompressors:
            raise KeyError(
                (
                    f"Decompressor for compression method: "
                    f"{decompressor.COMPRESSION_METHOD:s} already set."
                )
            )

        cls._decompressors[compression_method] = decompressor

    @classmethod
    def RegisterDecompressors(cls, decompressors):
        """Registers decompressors.

        The decompressors are identified based on their lower case compression
        method.

        Args:
          decompressors (list[type]): decompressor classes.

        Raises:
          KeyError: if decompressor is already set for the corresponding
              compression method.
        """
        for decompressor in decompressors:
            cls.RegisterDecompressor(decompressor)
