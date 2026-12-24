"""The compressed stream file-like object implementation."""

from dfvfs.compression import manager as compression_manager
from dfvfs.file_io import stream_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class CompressedStream(stream_io.TransformStream):
    """File input/output (IO) object of a compressed stream."""

    # The size of the compressed data buffer.
    _COMPRESSED_DATA_BUFFER_SIZE = 64 * 1024

    # Maximum uncompressed bytes produced per decompression step.
    _MAXIMUM_UNCOMPRESSED_DATA_SIZE = 8 * 1024 * 1024

    # Maximum total uncompressed stream size allowed (1 GiB).
    _MAXIMUM_STREAM_SIZE = 1024 * 1024 * 1024

    # Compression methods that support concatenated multi-stream files.
    _MULTI_STREAM_METHODS = frozenset(
        [
            definitions.COMPRESSION_METHOD_BZIP2,
            definitions.COMPRESSION_METHOD_XZ,
        ]
    )

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._compression_method = None
        self._strip_xz_padding = False

    def _Close(self):
        """Closes the file-like object."""
        self._strip_xz_padding = False
        super()._Close()

    def _GetBufferSize(self):
        """Retrieves the compressed data read buffer size.

        Returns:
          int: buffer size in bytes.
        """
        return self._COMPRESSED_DATA_BUFFER_SIZE

    def _GetTransformer(self):
        """Retrieves the decompressor.

        Returns:
          Decompressor: decompressor.

        Raises:
          OSError: if the compression method is unsupported.
        """
        decompressor = compression_manager.CompressionManager.GetDecompressor(
            self._compression_method
        )
        if not decompressor:
            raise OSError(
                f"Unsupported compression method: {self._compression_method!s}."
            )
        return decompressor

    def _HasBufferedTransformData(self):
        """Determines if the decompressor has buffered output ready.

        Returns:
          bool: True if more uncompressed data can be drained without reading.
        """
        if not self._transformer or self._transformer.eof:
            return False

        if not self._transformer.needs_input:
            return True

        return bool(
            self._input_data and self._compression_method in self._MULTI_STREAM_METHODS
        )

    def _IsTransformAtEnd(self):
        """Determines if the decompressor has reached end of stream.

        Returns:
          bool: True if the decompressor has reached end of stream.
        """
        if not self._transformer or not self._transformer.eof:
            return False

        if self._compression_method in self._MULTI_STREAM_METHODS:
            if self._compression_method == definitions.COMPRESSION_METHOD_XZ:
                self._strip_xz_padding = True
                self._input_data = self._input_data.lstrip(b"\x00")
            self._transformer = self._GetTransformer()
            return False

        return True

    def _ResetTransformState(self):
        """Resets the transformer and stream buffers to offset 0."""
        self._strip_xz_padding = False
        super()._ResetTransformState()

    def _Open(self):
        """Opens the file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        compression_method = getattr(self._path_spec, "compression_method", None)

        if compression_method is None:
            raise errors.PathSpecError("Path specification missing compression method.")

        if not compression_manager.CompressionManager.HasDecompressor(
            compression_method
        ):
            raise errors.PathSpecError(
                f"Unsupported compression method: {compression_method!s}."
            )

        self._compression_method = compression_method.lower()
        self._file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

    def _TransformData(self, input_data, finalize=False):
        """Decompresses a chunk of compressed bytes.

        Args:
          input_data (bytes): compressed bytes.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: uncompressed bytes and remaining compressed bytes.
        """
        if self._strip_xz_padding and input_data:
            input_data = input_data.lstrip(b"\x00")
            if not input_data:
                return b"", b""
            self._strip_xz_padding = False

        if finalize or not input_data and self._transformer.needs_input:
            return b"", b""

        return self._transformer.Decompress(
            input_data, max_length=self._MAXIMUM_UNCOMPRESSED_DATA_SIZE
        )
