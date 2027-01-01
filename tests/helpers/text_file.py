#!/usr/bin/env python3
"""Tests for the text file interface for file-like objects."""

import collections
import unittest

from dfvfs.helpers import text_file
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests import test_lib as shared_test_lib

# TODO: Add a test which tests reading a text file which is
# larger than the buffer size, and read lines until it crosses
# that original buffer size (to test if the buffer is correctly
# filled).


class TestFileObject:
    """In-memory file-like object."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name,unused-argument

    def __init__(self, data):
        """Initializes a file-like object.

        Args:
          data (bytes): data.
        """
        self._data = data
        self._offset = 0

    def get_size(self):
        """Retrieves the size of the data."""
        return len(self._data)

    def seek(self, offset, whence=0):
        """Seeks to an offset."""
        self._offset = offset

    def read(self, size):
        """Reads data at the current offset."""
        data = self._data[self._offset : self._offset + size]
        self._offset += len(data)
        return data


class TextFileTest(shared_test_lib.BaseTestCase):
    """The unit test for the text file object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()

    def testMaximumReadBufferSize(self):
        """Test the maximum read buffer size class constant."""
        self.assertEqual(text_file.TextFile.MAXIMUM_READ_BUFFER_SIZE, 16 * 1024 * 1024)

        # The private name is kept for backwards compatibility.
        # pylint: disable=protected-access
        self.assertEqual(
            text_file.TextFile._MAXIMUM_READ_BUFFER_SIZE,
            text_file.TextFile.MAXIMUM_READ_BUFFER_SIZE,
        )

        test_path = self._GetTestFilePath(["another_file"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        try:
            text_file_object = text_file.TextFile(file_object)

            with self.assertRaises(ValueError):
                text_file_object.readline(
                    size=text_file.TextFile.MAXIMUM_READ_BUFFER_SIZE + 1
                )

        finally:
            file_object.close()

    def testReadline(self):
        """Test the readline() function."""
        test_path = self._GetTestFilePath(["another_file"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        line = text_file_object.readline()
        self.assertEqual(line, "This is another file.\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 22)

        text_file_object = text_file.TextFile(file_object)

        line = text_file_object.readline(size=11)
        self.assertEqual(line, "This is ano")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 11)

    def testReadlineWithError(self):
        """Test the readline() function with an encoding error."""
        test_path = self._GetTestFilePath(["another_file_with_error"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        with self.assertRaises(UnicodeDecodeError):
            text_file_object.readline()

        text_file_object = text_file.TextFile(file_object, encoding_errors="replace")

        line = text_file_object.readline()
        self.assertEqual(line, "This is ano\ufffdher file.\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 22)

        text_file_object = text_file.TextFile(file_object)

        line = text_file_object.readline(size=11)
        self.assertEqual(line, "This is ano")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 11)

    def testReadlineUTF16(self):
        """Test the readline() function on UTF-16 encoded text."""
        test_path = self._GetTestFilePath(["another_file.utf16"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object, encoding="utf-16-le")

        line = text_file_object.readline()
        self.assertEqual(line, "This is another file.\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 46)

        text_file_object = text_file.TextFile(file_object, encoding="utf-16-le")

        line = text_file_object.readline(size=22)
        self.assertEqual(line, "This is ano")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 24)

    def testReadlineOddSizeUTF16(self):
        """Test that a size limit does not cut a UTF-16 code unit in half."""
        data = "ab\ncd\nefgh\n".encode("utf-16-le")

        text_file_object = text_file.TextFile(
            TestFileObject(data), encoding="utf-16-le"
        )

        # An odd size limit is rounded down to a code-unit multiple, so
        # reading with such a limit still reconstructs the whole text.
        lines = []
        while True:
            line = text_file_object.readline(size=5)
            if not line:
                break
            lines.append(line)

        self.assertEqual("".join(lines), "ab\ncd\nefgh\n")

        # The limit cuts at a code-unit boundary.
        data = "abcdefgh\n".encode("utf-16-le")
        text_file_object = text_file.TextFile(
            TestFileObject(data), encoding="utf-16-le"
        )
        self.assertEqual(text_file_object.readline(size=1), "")
        self.assertEqual(text_file_object.get_offset(), 0)
        line = text_file_object.readline(size=5)
        self.assertEqual(line, "ab")
        self.assertEqual(text_file_object.get_offset(), 4)

    def testReadlineMultipleLines(self):
        """Test the readline() function on multiple lines."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        line = text_file_object.readline()
        self.assertEqual(line, "place,user,password\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 20)

        line = text_file_object.readline(size=5)
        self.assertEqual(line, "bank,")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 25)

        line = text_file_object.readline()
        self.assertEqual(line, "joesmith,superrich\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 44)

        line = text_file_object.readline()
        self.assertEqual(line, "alarm system,-,1234\n")

        offset = text_file_object.get_offset()
        self.assertEqual(offset, 64)

    def testReadlineWithEndOfFileTruncation(self):
        """Test the readline() function with specified size at end of file."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        line = text_file_object.readline(size=24)
        self.assertEqual(line, "place,user,password\n")
        line = text_file_object.readline(size=24)
        self.assertEqual(line, "bank,joesmith,superrich\n")
        line = text_file_object.readline(size=24)
        self.assertEqual(line, "alarm system,-,1234\n")
        line = text_file_object.readline(size=24)
        self.assertEqual(line, "treasure chest,-,1111\n")
        line = text_file_object.readline(size=30)
        self.assertEqual(line, "uber secret laire,admin,admin\n")

    def testReadlines(self):
        """Test the readlines() function."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        lines = text_file_object.readlines()

        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0], "place,user,password\n")
        self.assertEqual(lines[1], "bank,joesmith,superrich\n")
        self.assertEqual(lines[2], "alarm system,-,1234\n")
        self.assertEqual(lines[3], "treasure chest,-,1111\n")
        self.assertEqual(lines[4], "uber secret laire,admin,admin\n")

    def testReadlinesWithSizeHint(self):
        """Test the readlines() function."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        lines = text_file_object.readlines(sizehint=60)

        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0], "place,user,password\n")
        self.assertEqual(lines[1], "bank,joesmith,superrich\n")
        self.assertEqual(lines[2], "alarm system,-,1234\n")

    def testReadlinesWithFileWithoutNewLineAtEnd(self):
        """Test reading lines from a file without a new line char at the end."""
        test_path = self._GetTestFilePath(["fls_bodyfile.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        lines = text_file_object.readlines()

        self.assertEqual(len(lines), 25)

    def testReadlineChunkedLargeBuffer(self):
        """Test reading many lines across several read buffer chunks."""
        expected_lines = [f"line {index:05d}\n" for index in range(5000)]
        expected_lines.append("last line without end of line")
        data = "".join(expected_lines).encode("utf-8")

        text_file_object = text_file.TextFile(TestFileObject(data))
        text_file_object.MAXIMUM_READ_BUFFER_SIZE = 4099

        self.assertEqual(list(text_file_object), expected_lines)
        self.assertEqual(text_file_object.get_offset(), len(data))

        # The buffered lines must be consumed in constant time per line.
        text_file_object = text_file.TextFile(TestFileObject(data))
        self.assertEqual(text_file_object.readline(), expected_lines[0])
        self.assertIsInstance(text_file_object._lines, collections.deque)

        # Unbounded readline() raises OSError if a line exceeds _MAXIMUM_LINE_SIZE.
        capped_text_file = text_file.TextFile(TestFileObject(b"A" * 128))
        capped_text_file.MAXIMUM_READ_BUFFER_SIZE = 16
        capped_text_file._MAXIMUM_LINE_SIZE = 32
        with self.assertRaises(OSError):
            capped_text_file.readline()

    def testIterator(self):
        """Test the iterator functionality."""
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = resolver.Resolver.OpenFileObject(
            test_os_path_spec, resolver_context=self._resolver_context
        )

        text_file_object = text_file.TextFile(file_object)

        lines = []
        for line in text_file_object:
            lines.append(line)

        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0], "place,user,password\n")
        self.assertEqual(lines[1], "bank,joesmith,superrich\n")
        self.assertEqual(lines[2], "alarm system,-,1234\n")
        self.assertEqual(lines[3], "treasure chest,-,1111\n")
        self.assertEqual(lines[4], "uber secret laire,admin,admin\n")

        # Context manager, tell(), and readline size error branches.
        file_object.seek(0)
        with text_file.TextFile(file_object) as context_text_file:
            self.assertEqual(context_text_file.tell(), 0)
            with self.assertRaises(ValueError):
                context_text_file.readline(size=-1)
            with self.assertRaises(ValueError):
                context_text_file.readline(
                    size=text_file.TextFile.MAXIMUM_READ_BUFFER_SIZE + 1
                )

    def testShortReadsSplitCRLFUTF16AndEmptyDecode(self):
        """Tests 2-byte files, size=0, split CRLF, UTF-16 alignment, and BOM."""
        # 2-byte file ending in newline must not fabricate a phantom blank line.
        short_text = text_file.TextFile(TestFileObject(b"a\n"))
        self.assertEqual(short_text.readlines(), ["a\n"])
        self.assertEqual(short_text.get_offset(), 2)

        # readline(size=0) returns empty string without advancing offset.
        zero_text = text_file.TextFile(TestFileObject(b"hello\n"))
        self.assertEqual(zero_text.readline(size=0), "")
        self.assertEqual(zero_text.get_offset(), 0)
        self.assertEqual(zero_text.readline(), "hello\n")

        # CRLF straddling a read buffer boundary is split properly.
        crlf_data = b"abcd\r\nefgh\r\n"
        crlf_text = text_file.TextFile(TestFileObject(crlf_data), end_of_line="\r\n")
        crlf_text.MAXIMUM_READ_BUFFER_SIZE = 5
        self.assertEqual(crlf_text.readlines(), ["abcd\r\n", "efgh\r\n"])

        # UTF-16-LE characters whose bytes contain 0x0a 0x00 at an odd offset
        # must not split mid-code-unit.
        utf16_payload = "\u0a41\u3000\nsecond\n".encode("utf-16-le")
        utf16_text = text_file.TextFile(
            TestFileObject(utf16_payload), encoding="utf-16-le"
        )
        self.assertEqual(utf16_text.readlines(), ["\u0a41\u3000\n", "second\n"])

        # UTF-16 with BOM splits lines properly.
        utf16_bom_payload = "first\nsecond\n".encode("utf-16")
        utf16_bom_text = text_file.TextFile(
            TestFileObject(utf16_bom_payload), encoding="utf-16"
        )
        self.assertEqual(utf16_bom_text.readlines(), ["first\n", "second\n"])

        # Decoded empty string at offset 0 (for example invalid byte with ignore)
        # does not raise IndexError on BOM check.
        bad_utf8 = text_file.TextFile(
            TestFileObject(b"\xffabc\n"), encoding="utf-8", encoding_errors="ignore"
        )
        self.assertEqual(bad_utf8.readline(size=1), "")
        self.assertEqual(bad_utf8.readline(), "abc\n")

        # readline(size) respects size even when _lines_buffer already holds bytes.
        buffered_text = text_file.TextFile(TestFileObject(b"line1\nabcdefghij\n"))
        buffered_text.MAXIMUM_READ_BUFFER_SIZE = 10
        self.assertEqual(buffered_text.readline(), "line1\n")
        self.assertEqual(buffered_text.readline(size=2), "ab")
        self.assertEqual(buffered_text.readline(size=2), "cd")
        self.assertEqual(buffered_text.readline(), "efghij\n")

        # UTF-16-BE BOM and UTF-32 BOM / LE / BE line splitting.
        utf16_be_bom = b"\xfe\xff" + "first\nsecond\n".encode("utf-16-be")
        self.assertEqual(
            text_file.TextFile(
                TestFileObject(utf16_be_bom), encoding="utf-16"
            ).readlines(),
            ["first\n", "second\n"],
        )

        for encoding, payload in (
            ("utf-32", "one\ntwo\n".encode("utf-32")),
            ("utf-32", b"\x00\x00\xfe\xff" + "one\ntwo\n".encode("utf-32-be")),
            ("utf-32-le", "one\ntwo\n".encode("utf-32-le")),
            ("utf-32-be", "one\ntwo\n".encode("utf-32-be")),
        ):
            self.assertEqual(
                text_file.TextFile(
                    TestFileObject(payload), encoding=encoding
                ).readlines(),
                ["one\n", "two\n"],
            )

        # Empty end_of_line does not raise ValueError on bytes.split(b"").
        no_eol_text = text_file.TextFile(TestFileObject(b"abcdef"), end_of_line="")
        self.assertEqual(no_eol_text.readlines(), ["abcdef"])

        # Multi-chunk single line without EOL reads completely without corruption.
        long_line = b"x" * 25000
        long_text = text_file.TextFile(TestFileObject(long_line))
        long_text.MAXIMUM_READ_BUFFER_SIZE = 1024
        self.assertEqual(long_text.readline(), "x" * 25000)

        # UTF-8-SIG encoding strips the leading BOM and splits lines cleanly.
        utf8_sig_data = b"\xef\xbb\xbfline1\nline2\n"
        utf8_sig_text = text_file.TextFile(
            TestFileObject(utf8_sig_data), encoding="utf-8-sig"
        )
        self.assertEqual(utf8_sig_text.readlines(), ["line1\n", "line2\n"])

        # Small readline(size) on UTF-8 BOM is monotonic and never splits a BOM.
        utf8_bom_small = text_file.TextFile(
            TestFileObject(b"\xef\xbb\xbfhello\n"), encoding="utf-8"
        )
        # typos:ignore
        self.assertEqual(utf8_bom_small.readline(size=3), "hel")
        self.assertEqual(utf8_bom_small.readline(), "lo\n")

        utf8_bom_mono = text_file.TextFile(
            TestFileObject(b"\xef\xbb\xbfabcdef\n"), encoding="utf-8"
        )
        self.assertEqual(utf8_bom_mono.readline(size=4), "abcd")

        utf8_bom_multibyte = text_file.TextFile(
            TestFileObject(b"\xef\xbb\xbf\xc3\xa9\n"), encoding="utf-8"
        )
        self.assertEqual(utf8_bom_multibyte.readline(size=4), "é\n")

        # UTF-16 EOL straddling a small read buffer boundary splits cleanly.
        utf16_straddle = text_file.TextFile(
            TestFileObject("ab\ncd\n".encode("utf-16-le")), encoding="utf-16-le"
        )
        utf16_straddle.MAXIMUM_READ_BUFFER_SIZE = 5
        self.assertEqual(utf16_straddle.readlines(), ["ab\n", "cd\n"])

        # Reading lines does not call file_object.get_size() upfront.
        class _NoGetSizeFileObject(TestFileObject):
            """File object that fails if get_size() is called."""

            # pylint: disable=invalid-name

            def get_size(self):
                """Raises AssertionError if called."""
                raise AssertionError("get_size() must not be called by TextFile")

        lazy_text = text_file.TextFile(_NoGetSizeFileObject(b"line1\nline2\n"))
        self.assertEqual(lazy_text.readline(), "line1\n")
        self.assertEqual(lazy_text.readlines(), ["line2\n"])


if __name__ == "__main__":
    unittest.main()
