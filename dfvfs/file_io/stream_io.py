"""Base file-like object for transformed (compressed, encoded, encrypted) streams."""

import abc
import os

from dfvfs.file_io import file_io


class TransformStream(file_io.FileIO):
    """Base file input/output (IO) object for sequential transform streams."""

    _DEFAULT_BUFFER_SIZE = 8 * 1024 * 1024

    # Maximum total transformed output stream size in bytes, or None if unbounded.
    _MAXIMUM_STREAM_SIZE = None

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._current_offset = 0
        self._file_object = None
        self._input_data = b""
        self._output_data = b""
        self._output_data_offset = 0
        self._output_data_size = 0
        self._output_stream_offset = 0
        self._parent_file_offset = 0
        self._realign_offset = True
        self._stream_size = None
        self._transform_finalized = False
        self._transformer = None

    def _AlignStreamOffset(self, target_stream_offset):
        """Aligns the stream with the target output offset.

        Args:
          target_stream_offset (int): target offset relative to the start of the
              output stream.

        Returns:
          bool: True if the target offset lies within the stream, False if end
              of stream was reached before the target offset.
        """
        if not self._transformer or target_stream_offset < self._output_stream_offset:
            self._ResetTransformState()

        buffer_offset = target_stream_offset - self._output_stream_offset
        if buffer_offset < self._output_data_size:
            self._output_data_offset = buffer_offset
            return True

        buffer_offset -= self._output_data_size

        while self._ReadNextTransformChunk():
            if buffer_offset < self._output_data_size:
                self._output_data_offset = buffer_offset
                return True

            buffer_offset -= self._output_data_size

        if self._stream_size is None:
            self._stream_size = self._output_stream_offset

        self._output_data_offset = self._output_data_size
        return False

    def _Close(self):
        """Closes the file-like object."""
        self._file_object = None
        self._input_data = b""
        self._output_data = b""
        self._output_data_offset = 0
        self._output_data_size = 0
        self._output_stream_offset = 0
        self._parent_file_offset = 0
        self._stream_size = None
        self._transform_finalized = False
        self._transformer = None

    def _GetBufferSize(self):
        """Retrieves the input read buffer size.

        Returns:
          int: input read buffer size in bytes.
        """
        return self._DEFAULT_BUFFER_SIZE

    def _GetStreamSize(self):
        """Determines the total size of the transformed output stream.

        Returns:
          int: output stream size in bytes.
        """
        self._ResetTransformState()
        self._realign_offset = True

        stream_size = 0
        while self._ReadNextTransformChunk():
            stream_size += self._output_data_size

        return stream_size

    @abc.abstractmethod
    def _GetTransformer(self):
        """Creates a fresh transform object (decompressor, decoder, or decrypter).

        Returns:
          object: transformer instance.
        """

    def _HasBufferedTransformData(self):
        """Determines if the transformer has buffered output without reading input.

        Returns:
          bool: True if the transformer can produce more output without reading
              more parent bytes.
        """
        return False

    def _IsTransformAtEnd(self):
        """Determines if the transformer has reached the end of its stream.

        Returns:
          bool: True if the transformer has reached end of stream.
        """
        return False

    def _ReadNextTransformChunk(self):
        """Reads and transforms the next chunk into the output buffer.

        Returns:
          bool: True if output data was produced or input was consumed and
              further chunks may follow, False when end of stream is reached.
        """
        self._output_stream_offset += self._output_data_size
        self._output_data = b""
        self._output_data_offset = 0
        self._output_data_size = 0

        if self._transform_finalized or self._IsTransformAtEnd():
            return False

        succeeded = False
        try:
            while self._HasBufferedTransformData():
                self._output_data, self._input_data = self._TransformData(
                    self._input_data, finalize=False
                )
                self._output_data_size = len(self._output_data)
                self._CheckMaximumStreamSize()
                if self._output_data_size > 0:
                    succeeded = True
                    return True
                if self._IsTransformAtEnd():
                    succeeded = True
                    return False

            self._file_object.seek(self._parent_file_offset, os.SEEK_SET)
            read_data = self._file_object.read(self._GetBufferSize())
            read_count = len(read_data)
            self._parent_file_offset += read_count

            if read_count > 0:
                self._input_data = b"".join([self._input_data, read_data])
                self._output_data, self._input_data = self._TransformData(
                    self._input_data, finalize=False
                )
                self._output_data_size = len(self._output_data)
                self._CheckMaximumStreamSize()
                succeeded = True
                return True

            if self._input_data or self._ShouldFinalizeOnEOF():
                self._output_data, self._input_data = self._TransformData(
                    self._input_data, finalize=True
                )
                self._output_data_size = len(self._output_data)
                self._CheckMaximumStreamSize()
                self._transform_finalized = True
                succeeded = True
                return self._output_data_size > 0

            self._transform_finalized = True
            succeeded = True
            return False
        finally:
            if not succeeded:
                self._input_data = b""
                self._output_data = b""
                self._output_data_offset = 0
                self._output_data_size = 0
                self._realign_offset = True
                self._transformer = None

    def _CheckMaximumStreamSize(self):
        """Verifies that total transformed output does not exceed the limit.

        Raises:
          OSError: if the transformed output exceeds _MAXIMUM_STREAM_SIZE.
        """
        if (
            self._MAXIMUM_STREAM_SIZE is not None
            and self._output_stream_offset + self._output_data_size
            > self._MAXIMUM_STREAM_SIZE
        ):
            self._output_data = b""
            self._output_data_offset = 0
            self._output_data_size = 0
            self._realign_offset = True
            self._transformer = None
            raise OSError(
                f"Stream size exceeds maximum supported size: "
                f"{self._MAXIMUM_STREAM_SIZE:d}."
            )

    def _ResetTransformState(self):
        """Resets the transformer and stream buffers to offset 0."""
        self._parent_file_offset = 0
        self._output_stream_offset = 0
        self._transformer = None
        self._input_data = b""
        self._output_data = b""
        self._output_data_offset = 0
        self._output_data_size = 0
        self._transform_finalized = False
        self._transformer = self._GetTransformer()

    def _ShouldFinalizeOnEOF(self):
        """Determines if _TransformData should be called with finalize=True at EOF.

        Returns:
          bool: True if finalization should run when parent reaches EOF.
        """
        return False

    @abc.abstractmethod
    def _TransformData(self, input_data, finalize=False):
        """Transforms a chunk of input bytes into output bytes.

        Args:
          input_data (bytes): buffered input bytes.
          finalize (Optional[bool]): True if end of input has been reached.

        Returns:
          tuple[bytes, bytes]: transformed output bytes and remaining input bytes.
        """

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, size=None):
        """Reads bytes from the file-like object at the current offset.

        The function will read a specified number of bytes or all of the remaining
        data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None or negative
              is all remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if self._current_offset < 0:
            raise OSError(
                f"Invalid current offset: {self._current_offset:d} value less than "
                f"zero."
            )

        if self._stream_size is not None:
            if self._stream_size < 0:
                raise OSError("Invalid stream size.")

            if self._current_offset >= self._stream_size:
                return b""

        if size == 0:
            return b""

        if self._realign_offset:
            in_bounds = self._AlignStreamOffset(self._current_offset)
            self._realign_offset = False
            if not in_bounds:
                return b""

        read_to_end = size is None or size < 0
        if self._stream_size is not None:
            remaining_stream_size = self._stream_size - self._current_offset
            if read_to_end or size > remaining_stream_size:
                size = remaining_stream_size
                read_to_end = False

        if not read_to_end and size == 0:
            return b""

        output_data_parts = []
        original_offset = self._current_offset
        succeeded = False
        try:
            if read_to_end:
                while True:
                    available_size = self._output_data_size - self._output_data_offset
                    if available_size > 0:
                        output_data_parts.append(
                            self._output_data[self._output_data_offset :]
                        )
                        self._output_data_offset = self._output_data_size
                        self._current_offset += available_size

                    if not self._ReadNextTransformChunk():
                        if self._stream_size is None:
                            self._stream_size = self._output_stream_offset
                        break

                succeeded = True
                return b"".join(output_data_parts)

            while self._output_data_offset + size > self._output_data_size:
                available_size = self._output_data_size - self._output_data_offset
                if available_size > 0:
                    output_data_parts.append(
                        self._output_data[self._output_data_offset :]
                    )
                    self._output_data_offset = self._output_data_size
                    self._current_offset += available_size
                    size -= available_size

                if self._stream_size is not None and self._current_offset >= (
                    self._stream_size
                ):
                    break

                if not self._ReadNextTransformChunk():
                    if self._stream_size is None:
                        self._stream_size = self._output_stream_offset
                    break

            if size > 0:
                available_size = self._output_data_size - self._output_data_offset
                actual_size = min(size, available_size)
                if actual_size > 0:
                    slice_start_offset = self._output_data_offset
                    slice_end_offset = slice_start_offset + actual_size

                    output_data_parts.append(
                        self._output_data[slice_start_offset:slice_end_offset]
                    )
                    self._output_data_offset += actual_size
                    self._current_offset += actual_size

            succeeded = True
            return b"".join(output_data_parts)
        finally:
            if not succeeded:
                self._current_offset = original_offset

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional[int]): value that indicates whether offset is an
              absolute or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if self._current_offset < 0:
            raise OSError(
                f"Invalid current offset: {self._current_offset:d} value less than "
                f"zero."
            )

        if whence == os.SEEK_CUR:
            offset += self._current_offset

        elif whence == os.SEEK_END:
            if self._stream_size is None:
                self._stream_size = self._GetStreamSize()
                if self._stream_size is None:
                    raise OSError("Invalid stream size.")

            offset += self._stream_size

        elif whence != os.SEEK_SET:
            raise OSError("Unsupported whence.")

        if offset < 0:
            raise OSError("Invalid offset value less than zero.")

        if offset != self._current_offset:
            self._current_offset = offset
            self._realign_offset = True

    def get_offset(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset in the stream.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._current_offset

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the stream.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if self._stream_size is None:
            self._stream_size = self._GetStreamSize()

        return self._stream_size
