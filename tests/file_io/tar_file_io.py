#!/usr/bin/env python3
"""Tests for the TAR extracted file-like object."""

import io
import tarfile
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.file_io import tar_file_io
from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context

from tests.file_io import test_lib


class TARFileTest(test_lib.SyslogTestCase):
    """The unit test for a TAR extracted file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        super().setUp()
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["tar", "syslog.tar"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._tar_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR, location="/syslog", parent=test_os_path_spec
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestSeekFileObject(file_object)

    def testRead(self):
        """Test the read functionality."""
        file_object = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testEdgeCasesAndErrors(self):
        """Tests TARFile error handling and closed-state operations."""
        closed_file = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        with self.assertRaises(OSError):
            closed_file.read()
        with self.assertRaises(OSError):
            closed_file.seek(0)
        with self.assertRaises(OSError):
            closed_file.get_offset()
        with self.assertRaises(OSError):
            closed_file.get_size()

        missing_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/missing",
            parent=self._tar_path_spec.parent,
        )
        with self.assertRaises(OSError):
            tar_file_io.TARFile(self._resolver_context, missing_path_spec).Open()

        root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TAR,
            location="/",
            parent=self._tar_path_spec.parent,
        )
        with self.assertRaises(OSError):
            tar_file_io.TARFile(self._resolver_context, root_path_spec).Open()

        open_file = tar_file_io.TARFile(self._resolver_context, self._tar_path_spec)
        open_file.Open()
        try:
            open_file._current_offset = -1
            with self.assertRaises(OSError):
                open_file.read(1)
            open_file._current_offset = 0
            self.assertEqual(open_file.read(0), b"")
            all_data = open_file.read(-1)
            self.assertEqual(len(all_data), open_file.get_size())
            self.assertEqual(open_file.read(), b"")
            self.assertEqual(open_file.read(16), b"")

            # Sequential reads do not redundantly seek the underlying reader.
            seek_calls = []
            original_seek = open_file._tar_ext_file.seek

            def _CountingSeek(offset, whence=0):
                """Records seek calls on the underlying tarfile reader."""
                seek_calls.append((offset, whence))
                return original_seek(offset, whence)

            open_file._tar_ext_file.seek = _CountingSeek
            open_file.seek(0)
            self.assertEqual(len(open_file.read(10)), 10)
            self.assertEqual(len(open_file.read(10)), 10)
            self.assertEqual(len(seek_calls), 1)

            # Truncated TAR member read raises OSError instead of tarfile.ReadError.
            def _RaiseReadError(_size=-1):
                """Simulates truncated TAR stream raising tarfile.ReadError."""
                raise tarfile.ReadError("unexpected end of data")

            open_file._current_offset = 0
            open_file._tar_ext_file.read = _RaiseReadError
            with self.assertRaises(OSError):
                open_file.read(16)
        finally:
            open_file.close()

        # Oversized sparse PAX TAR member and negative size are rejected on Open.
        for pax_headers in (
            {
                "GNU.sparse.major": "1",
                "GNU.sparse.minor": "0",
                "GNU.sparse.name": "bomb.bin",
                "GNU.sparse.realsize": str(2 * 1024 * 1024 * 1024),
                "GNU.sparse.map": "0,0",
            },
            {
                "GNU.sparse.major": "1",
                "GNU.sparse.minor": "0",
                "GNU.sparse.name": "neg.bin",
                "GNU.sparse.realsize": "-10",
                "GNU.sparse.map": "0,0",
            },
        ):
            sparse_buffer = io.BytesIO()
            with tarfile.open(
                fileobj=sparse_buffer, mode="w", format=tarfile.PAX_FORMAT
            ) as archive:
                info = tarfile.TarInfo(pax_headers["GNU.sparse.name"])
                info.size = 0
                info.pax_headers = pax_headers
                archive.addfile(info, io.BytesIO(b""))

            sparse_parent = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_FAKE,
                location=f"/{pax_headers['GNU.sparse.name']:s}.tar",
            )
            sparse_io = fake_file_io.FakeFile(
                self._resolver_context, sparse_parent, sparse_buffer.getvalue()
            )
            sparse_io.Open()
            self._resolver_context.CacheFileObject(sparse_parent, sparse_io)
            sparse_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TAR,
                location=f"/{pax_headers['GNU.sparse.name']:s}",
                parent=sparse_parent,
            )
            with self.assertRaises(OSError):
                tar_file_io.TARFile(self._resolver_context, sparse_spec).Open()


if __name__ == "__main__":
    unittest.main()
