#!/usr/bin/env python3
"""Tests for the dtFabric data format helpers."""

import unittest

from dtfabric import errors as dtfabric_errors

from dfvfs.file_io import fake_file_io
from dfvfs.lib import data_format
from dfvfs.lib import errors
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context as dfvfs_context

from tests import test_lib as shared_test_lib


class _VariableSizeMap:
    """Fake dtFabric data type map that grows twice before mapping."""

    name = "test_structure"

    def __init__(self, fail_mapping=False, stuck_hint=False):
        """Initializes the fake data type map."""
        self._calls = 0
        self._fail_mapping = fail_mapping
        self._stuck_hint = stuck_hint

    def GetSizeHint(self, context=None):  # pylint: disable=unused-argument
        """Returns progressively larger size hints."""
        if self._stuck_hint:
            return 2 if self._calls > 0 else 2
        return [2, 4, 6][min(self._calls, 2)]

    def MapByteStream(
        self, byte_stream, context=None
    ):  # pylint: disable=unused-argument
        """Maps a byte stream once 6 bytes have been read."""
        self._calls += 1
        if self._fail_mapping:
            raise dtfabric_errors.MappingError("bad mapping")
        if len(byte_stream) < 6:
            raise dtfabric_errors.ByteStreamTooSmallError("need more")
        return byte_stream


class DataFormatTest(shared_test_lib.BaseTestCase):
    """Tests for the DataFormat helper class."""

    # pylint: disable=protected-access

    def testReadDataAndStructure(self):
        """Tests _ReadData and _ReadStructureFromFileObject."""
        resolver_context = dfvfs_context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/data.bin")
        file_object = fake_file_io.FakeFile(resolver_context, path_spec, b"abcdefgh")
        file_object.Open()

        helper = data_format.DataFormat()
        self.assertEqual(helper._ReadData(file_object, 2, 4), b"cdef")

        with self.assertRaises(ValueError):
            helper._ReadData(None, 0, 1)

        with self.assertRaises(errors.FileFormatError):
            helper._ReadData(file_object, 6, 4)

        with self.assertRaises(ValueError):
            helper._ReadStructureFromFileObject(file_object, 0, None)

        value, size = helper._ReadStructureFromFileObject(
            file_object, 1, _VariableSizeMap()
        )
        self.assertEqual(value, b"bcdefg")
        self.assertEqual(size, 6)

        with self.assertRaises(errors.FileFormatError):
            helper._ReadStructureFromFileObject(
                file_object, 0, _VariableSizeMap(fail_mapping=True)
            )

        with self.assertRaises(errors.FileFormatError):
            helper._ReadStructureFromFileObject(
                file_object, 0, _VariableSizeMap(stuck_hint=True)
            )


if __name__ == "__main__":
    unittest.main()
