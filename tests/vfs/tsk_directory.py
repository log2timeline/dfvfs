#!/usr/bin/env python3
"""Tests for the directory implementation using the SleuthKit (TSK)."""

import types
import unittest

import pytsk3

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.vfs import tsk_directory
from dfvfs.vfs import tsk_file_system

from tests import test_lib as shared_test_lib


class TSKDirectoryTest(shared_test_lib.BaseTestCase):
    """Tests the TSK directory."""

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        self._tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=self._raw_path_spec
        )

        self._file_system = tsk_file_system.TSKFileSystem(
            self._resolver_context, self._tsk_path_spec
        )
        self._file_system.Open()

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testInitialize(self):
        """Tests the __init__ function."""
        directory = tsk_directory.TSKDirectory(self._file_system, self._tsk_path_spec)

        self.assertIsNotNone(directory)

    def testEntriesGenerator(self):
        """Tests the _EntriesGenerator function."""
        directory = tsk_directory.TSKDirectory(self._file_system, self._tsk_path_spec)

        self.assertIsNotNone(directory)

        entries = list(directory.entries)
        self.assertEqual(len(entries), 5)

    def testGetEntriesWithTSKFile(self):
        """Tests the GetEntriesWithTSKFile function."""
        directory = tsk_directory.TSKDirectory(self._file_system, self._tsk_path_spec)

        entries = list(directory.GetEntriesWithTSKFile())
        self.assertEqual(len(entries), 5)

        # Keep the TSK files after the directory has been enumerated.
        for path_spec, tsk_file in entries:
            self.assertEqual(path_spec.inode, tsk_file.info.meta.addr)

        self.assertEqual(
            [path_spec for path_spec, _ in entries], list(directory.entries)
        )

    def testEdgeCasesAndErrors(self):
        """Tests TSKDirectory open_dir error and malformed directory entry skipping."""

        # open_dir OSError raises BackEndError.
        def _FailOpenDirectory(**_kwargs):
            """Raises OSError."""
            raise OSError("open_dir failed")

        fail_file_system = types.SimpleNamespace(
            GetFsInfo=lambda: types.SimpleNamespace(open_dir=_FailOpenDirectory)
        )
        with self.assertRaises(errors.BackEndError):
            list(
                tsk_directory.TSKDirectory(
                    fail_file_system, self._tsk_path_spec
                ).entries
            )

        # Invalid inode types/values and NUL locations raise BackEndError.
        for bad_inode in (True, -1, "2", 1 << 64):
            bad_inode_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_TSK,
                inode=bad_inode,
                parent=self._raw_path_spec,
            )
            with self.assertRaises(errors.BackEndError):
                list(
                    tsk_directory.TSKDirectory(
                        self._file_system, bad_inode_spec
                    ).entries
                )

        nul_location_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/bad\x00dir",
            parent=self._raw_path_spec,
        )
        with self.assertRaises(errors.BackEndError):
            list(
                tsk_directory.TSKDirectory(self._file_system, nul_location_spec).entries
            )

        # Synthetic directory entries exercising skip guards (missing attrs,
        # inode 0 on non-NTFS, unallocated name, non-UTF8 name).
        synthetic_entries = [
            types.SimpleNamespace(info=None),
            types.SimpleNamespace(info=types.SimpleNamespace(fs_info=None)),
            types.SimpleNamespace(
                info=types.SimpleNamespace(fs_info=object(), meta=None)
            ),
            types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=object(), meta=types.SimpleNamespace()
                )
            ),
            types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=object(), meta=types.SimpleNamespace(addr=0)
                )
            ),
            types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=object(),
                    meta=types.SimpleNamespace(addr=5),
                    name=types.SimpleNamespace(
                        flags=pytsk3.TSK_FS_NAME_FLAG_UNALLOC, name=b"del"
                    ),
                )
            ),
            types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=object(),
                    meta=types.SimpleNamespace(addr=6),
                    name=types.SimpleNamespace(flags=0, name=b"\xff\xfe"),
                )
            ),
            types.SimpleNamespace(
                info=types.SimpleNamespace(
                    fs_info=object(),
                    meta=types.SimpleNamespace(addr=7),
                    name=types.SimpleNamespace(flags=0, name=b""),
                )
            ),
        ]
        synthetic_file_system = types.SimpleNamespace(
            PATH_SEPARATOR="/",
            IsNTFS=lambda: False,
            JoinPath=self._file_system.JoinPath,
            GetFsInfo=lambda: types.SimpleNamespace(
                open_dir=lambda **_kwargs: synthetic_entries
            ),
        )
        results = list(
            tsk_directory.TSKDirectory(
                synthetic_file_system, self._tsk_path_spec
            ).entries
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].inode, 7)
        self.assertIsNone(results[0].location)


if __name__ == "__main__":
    unittest.main()
