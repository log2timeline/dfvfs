"""The encoded stream file-like object implementation."""

from dfvfs.encoding import manager as encoding_manager
from dfvfs.file_io import stream_io
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class EncodedStream(stream_io.TransformStream):
    """File input/output (IO) object of an encoded stream."""

    # The size of the encoded data buffer.
    _ENCODED_DATA_BUFFER_SIZE = 8 * 1024 * 1024

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._encoding_method = None

    def _GetBufferSize(self):
        """Retrieves the encoded data read buffer size.

        Returns:
          int: buffer size in bytes.
        """
        return self._ENCODED_DATA_BUFFER_SIZE

    def _GetTransformer(self):
        """Retrieves the decoder.

        Returns:
          Decoder: decoder.

        Raises:
          OSError: if the encoding method is unsupported.
        """
        decoder = encoding_manager.EncodingManager.GetDecoder(self._encoding_method)
        if not decoder:
            raise OSError(f"Unsupported encoding method: {self._encoding_method!s}.")
        return decoder

    def _Open(self):
        """Opens the file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        encoding_method = getattr(self._path_spec, "encoding_method", None)

        if encoding_method is None:
            raise errors.PathSpecError("Path specification missing encoding method.")

        if not encoding_manager.EncodingManager.HasDecoder(encoding_method):
            raise errors.PathSpecError(
                f"Unsupported encoding method: {encoding_method!s}."
            )

        self._encoding_method = encoding_method
        self._file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

    def _ShouldFinalizeOnEOF(self):
        """Determines if _TransformData should be called with finalize=True at EOF.

        Returns:
          bool: True since decoders finalize on end of input.
        """
        return True

    def _TransformData(self, input_data, finalize=False):
        """Decodes a chunk of encoded bytes.

        Args:
          input_data (bytes): encoded bytes.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: decoded bytes and remaining encoded bytes.
        """
        if not input_data:
            return b"", b""

        return self._transformer.Decode(input_data, finalize=finalize)

    def SetDecodedStreamSize(self, decoded_stream_size):
        """Sets the decoded stream size.

        This function is used to set the decoded stream size if it can be
        determined separately.

        Args:
          decoded_stream_size (int): size of the decoded stream in bytes.

        Raises:
          OSError: if the file-like object is already open.
          ValueError: if the decoded stream size is invalid.
        """
        if self._is_open:
            raise OSError("Already open.")

        if decoded_stream_size < 0:
            raise ValueError(
                f"Invalid decoded stream size: {decoded_stream_size:d} value out "
                f"of bounds."
            )

        self._stream_size = decoded_stream_size
