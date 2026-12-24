"""A text file interface for file-like objects."""

import codecs
import collections
import os

# Since this class implements the readlines file-like object interface
# the names of the interface functions are in lower case as an exception
# to the normal naming convention.


class TextFile:
    """Text file interface for file-like objects."""

    # The maximum allowed size of the read buffer.
    MAXIMUM_READ_BUFFER_SIZE = 16 * 1024 * 1024

    # Deprecated alias of MAXIMUM_READ_BUFFER_SIZE kept for read-only backwards
    # compatibility, overriding it does not affect readline().
    _MAXIMUM_READ_BUFFER_SIZE = MAXIMUM_READ_BUFFER_SIZE

    # The maximum allowed byte length of a single line when size is unbounded.
    _MAXIMUM_LINE_SIZE = 64 * 1024 * 1024

    def __init__(
        self, file_object, encoding="utf-8", encoding_errors="strict", end_of_line="\n"
    ):
        """Initializes the text file.

        Args:
          file_object (FileIO): a file-like object to read from.
          encoding (Optional[str]): text encoding.
          encoding_errors (Optional[str]): text encoding errors handler.
          end_of_line (Optional[str]): end of line indicator.
        """
        super().__init__()
        self._bom = b""
        self._code_unit_size = 1
        self._current_offset = 0
        self._encoding = encoding
        self._encoding_errors = encoding_errors
        self._file_object = file_object
        self._file_object_size = file_object.get_size()
        self._lines = collections.deque()
        self._lines_buffer = b""
        self._lines_buffer_offset = 0
        self._resolved_encoding = encoding

        normalized_encoding = codecs.lookup(encoding).name
        if normalized_encoding in ("utf-8", "utf-8-sig"):
            self._resolved_encoding = "utf-8"
            self._bom = codecs.BOM_UTF8
        elif normalized_encoding == "utf-16":
            self._code_unit_size = 2
            self._resolved_encoding = self._DetectUTF16Encoding()
            if self._resolved_encoding == "utf-16-be":
                self._bom = codecs.BOM_UTF16_BE
            else:
                self._bom = codecs.BOM_UTF16_LE
        elif normalized_encoding == "utf-16-be":
            self._code_unit_size = 2
            self._bom = codecs.BOM_UTF16_BE
        elif normalized_encoding == "utf-16-le":
            self._code_unit_size = 2
            self._bom = codecs.BOM_UTF16_LE
        elif normalized_encoding == "utf-32":
            self._code_unit_size = 4
            self._resolved_encoding = self._DetectUTF32Encoding()
            if self._resolved_encoding == "utf-32-be":
                self._bom = codecs.BOM_UTF32_BE
            else:
                self._bom = codecs.BOM_UTF32_LE
        elif normalized_encoding == "utf-32-be":
            self._code_unit_size = 4
            self._bom = codecs.BOM_UTF32_BE
        elif normalized_encoding == "utf-32-le":
            self._code_unit_size = 4
            self._bom = codecs.BOM_UTF32_LE

        self._end_of_line = end_of_line.encode(self._resolved_encoding)
        self._end_of_line_length = len(self._end_of_line)

    def __enter__(self):
        """Enters a with statement."""
        return self

    def __exit__(self, unused_type, unused_value, unused_traceback):
        """Exits a with statement."""
        # TODO: do we want to close the file_object here, for example in
        # combination with a flag value to have TextFile manage the file_object?
        return

    def __iter__(self):
        """Returns a line of text.

        Yields:
          str: line of text.
        """
        line = self.readline()
        while line:
            yield line
            line = self.readline()

    def _DetectUTF16Encoding(self):
        """Detects UTF-16 byte order from a leading byte-order mark.

        Returns:
          str: utf-16-be or utf-16-le.
        """
        if self._file_object_size >= 2:
            self._file_object.seek(0, os.SEEK_SET)
            header = self._file_object.read(2)
            if header == b"\xfe\xff":
                return "utf-16-be"

        return "utf-16-le"

    def _DetectUTF32Encoding(self):
        """Detects UTF-32 byte order from a leading byte-order mark.

        Returns:
          str: utf-32-be or utf-32-le.
        """
        if self._file_object_size >= 4:
            self._file_object.seek(0, os.SEEK_SET)
            header = self._file_object.read(4)
            if header == b"\x00\x00\xfe\xff":
                return "utf-32-be"

        return "utf-32-le"

    def _SplitEncodedLines(self, data, alignment_offset=0):
        """Splits encoded byte data on code-unit-aligned end-of-line markers.

        Args:
          data (bytes): encoded byte data.
          alignment_offset (Optional[int]): byte offset within data where the
              first full code unit begins.

        Returns:
          list[bytes]: split segments where the last element is the trailing
              partial line after the last end-of-line marker.
        """
        if not self._end_of_line:
            return [data]

        if self._code_unit_size == 1:
            return data.split(self._end_of_line)

        segments = []
        start_offset = 0
        search_offset = 0
        data_length = len(data)
        eol = self._end_of_line
        eol_length = self._end_of_line_length
        unit_size = self._code_unit_size

        while search_offset < data_length:
            match_offset = data.find(eol, search_offset)
            if match_offset == -1:
                break

            remainder = (match_offset - alignment_offset) % unit_size
            if remainder == 0:
                segments.append(data[start_offset:match_offset])
                start_offset = match_offset + eol_length
                search_offset = start_offset
            else:
                # Advance to the next code-unit boundary.
                search_offset = match_offset + (unit_size - remainder)

        segments.append(data[start_offset:])
        return segments

    # Note: that the following functions do not follow the style guide
    # because they are part of the readline file-like object interface.
    # pylint: disable=invalid-name

    def readline(self, size=None):
        """Reads a single line of text.

        The functions reads one entire line from the file-like object. A trailing
        end-of-line indicator (newline by default) is kept in the string (but may
        be absent when a file ends with an incomplete line). An empty string is
        returned only when end-of-file is encountered immediately.

        Args:
          size (Optional[int]): maximum byte size to read. If present and
              non-negative, it is a maximum byte count (including the trailing
              end-of-line) and an incomplete line may be returned.

        Returns:
          str: line of text.

        Raises:
          OSError: if an unbounded line exceeds _MAXIMUM_LINE_SIZE.
          UnicodeDecodeError: if a line cannot be decoded and encoding errors is
              set to strict.
          ValueError: if the size is smaller than zero or exceeds the maximum
              (as defined by MAXIMUM_READ_BUFFER_SIZE).
        """
        if size is not None and size < 0:
            raise ValueError("Invalid size value smaller than zero.")

        if size is not None and size > self.MAXIMUM_READ_BUFFER_SIZE:
            raise ValueError("Invalid size value exceeds maximum.")

        if size == 0:
            return ""

        if (
            self._current_offset == 0
            and self._lines_buffer_offset == 0
            and not self._lines
            and not self._lines_buffer
            and self._bom
            and self._file_object_size >= len(self._bom)
        ):
            bom_length = len(self._bom)
            self._file_object.seek(0, os.SEEK_SET)
            header = self._file_object.read(bom_length)
            if header == self._bom:
                self._current_offset = bom_length
                self._lines_buffer_offset = bom_length

        pending_parts = [self._lines_buffer] if self._lines_buffer else []
        pending_size = len(self._lines_buffer)
        self._lines_buffer = b""
        overlap_target = max(self._end_of_line_length - 1, 0)

        while not self._lines and not (size and pending_size >= size):
            if self._lines_buffer_offset >= self._file_object_size:
                if pending_parts:
                    self._lines.append(b"".join(pending_parts))
                    pending_parts = []
                    pending_size = 0
                else:
                    return ""
                break

            read_size = size
            if not read_size:
                read_size = self.MAXIMUM_READ_BUFFER_SIZE

            if self._lines_buffer_offset + read_size > self._file_object_size:
                read_size = self._file_object_size - self._lines_buffer_offset

            self._file_object.seek(self._lines_buffer_offset, os.SEEK_SET)
            read_buffer = self._file_object.read(read_size)
            if not read_buffer:
                if pending_parts:
                    self._lines.append(b"".join(pending_parts))
                    pending_parts = []
                    pending_size = 0
                else:
                    return ""
                break

            read_start_offset = self._lines_buffer_offset
            self._lines_buffer_offset += len(read_buffer)

            tail_length = min(pending_size, overlap_target)
            tail_parts = []
            remaining_tail = tail_length
            while remaining_tail > 0 and pending_parts:
                part = pending_parts.pop()
                if len(part) <= remaining_tail:
                    tail_parts.append(part)
                    remaining_tail -= len(part)
                else:
                    cut_offset = len(part) - remaining_tail
                    pending_parts.append(part[:cut_offset])
                    tail_parts.append(part[cut_offset:])
                    remaining_tail = 0

            tail_parts.reverse()
            tail_parts.append(read_buffer)
            scan_buffer = b"".join(tail_parts)
            scan_start_offset = read_start_offset - tail_length
            alignment_offset = (-scan_start_offset) % self._code_unit_size

            lines = self._SplitEncodedLines(
                scan_buffer, alignment_offset=alignment_offset
            )
            if len(lines) == 1:
                pending_parts.append(scan_buffer)
                pending_size += len(read_buffer)
                if not size and pending_size > self._MAXIMUM_LINE_SIZE:
                    raise OSError(
                        (
                            f"Line size exceeds maximum supported size: "
                            f"{self._MAXIMUM_LINE_SIZE:d}."
                        )
                    )
            else:
                if pending_parts:
                    pending_parts.append(lines[0])
                    lines[0] = b"".join(pending_parts)
                    pending_parts = []

                trailing_buffer = lines.pop()
                pending_parts = [trailing_buffer] if trailing_buffer else []
                pending_size = len(trailing_buffer)

                end_of_line = self._end_of_line
                self._lines = collections.deque(line + end_of_line for line in lines)

            if (
                not self._lines
                and pending_parts
                and self._lines_buffer_offset >= self._file_object_size
            ):
                self._lines.append(b"".join(pending_parts))
                pending_parts = []
                pending_size = 0

        if not self._lines:
            combined_buffer = b"".join(pending_parts)
            if size and len(combined_buffer) > size:
                line = combined_buffer[:size]
                self._lines_buffer = combined_buffer[size:]
            else:
                line = combined_buffer
                self._lines_buffer = b""

        else:
            self._lines_buffer = b"".join(pending_parts)
            if not size or size >= len(self._lines[0]):
                line = self._lines.popleft()
            else:
                line = self._lines[0]
                self._lines[0] = line[size:]
                line = line[:size]

        last_offset = self._current_offset
        self._current_offset += len(line)

        decoded_line = line.decode(self._resolved_encoding, self._encoding_errors)

        # Remove a byte-order mark at the start of the file.
        if last_offset == 0 and decoded_line.startswith("\ufeff"):
            decoded_line = decoded_line[1:]

        return decoded_line

    def readlines(self, sizehint=None):
        """Reads lines of text.

        The function reads until EOF using readline() and return a list containing
        the lines read.

        Args:
          sizehint (Optional[int]): maximum byte size to read. If present, instead
              of reading up to EOF, whole lines totaling sizehint bytes are read.

        Returns:
          list[str]: lines of text.
        """
        if sizehint is None or sizehint <= 0:
            sizehint = None

        lines = []
        lines_byte_size = 0
        line = self.readline()

        while line:
            lines.append(line)

            if sizehint is not None:
                lines_byte_size += len(line)

                if lines_byte_size >= sizehint:
                    break

            line = self.readline()

        return lines

    # get_offset() is preferred above tell() by the libbfio layer used in libyal.
    def get_offset(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset into the file-like object.
        """
        return self._current_offset

    # Pythonesque alias for get_offset().
    def tell(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset into the file-like object.
        """
        return self._current_offset
