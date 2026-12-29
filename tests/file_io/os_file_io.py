#!/usr/bin/env python3
"""Tests for the operating system file-like object implementation."""

import os
import shutil
import stat
import tempfile
import types
import unittest

import pysmdev

from dfvfs.file_io import os_file_io
from dfvfs.file_io import raw_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.path import os_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import os_directory

from tests import test_lib as shared_test_lib

# TODO: add tests that mock the device handling behavior.
# TODO: add tests that mock the access denied behavior.


class _FakeSMDevHandle:
    """Fake pysmdev handle."""

    # Note: that the following functions do not follow the style guide
    # because they are part of the pysmdev handle interface.
    # pylint: disable=invalid-name

    media_size = 512

    def __init__(self):
        """Initializes a fake handle."""
        self._data = b"0123456789abcdef" * 32
        self._offset = 0
        self.closed = False
        self.read_sizes = []

    def open(self, _location, mode="r"):
        """No-op open."""
        _ = mode

    def close(self):
        """Marks handle closed."""
        self.closed = True

    def tell(self):
        """Returns current offset."""
        return self._offset

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks within fake device data."""
        if whence == os.SEEK_CUR:
            offset += self._offset
        elif whence == os.SEEK_END:
            offset += self.media_size
        self._offset = offset

    def read(self, size):
        """Reads up to size bytes and records requested chunk size."""
        self.read_sizes.append(size)
        chunk = self._data[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk


class OSFileTest(shared_test_lib.BaseTestCase):
    """The unit test for the operating system file-like object."""

    # pylint: disable=protected-access

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        self._path_spec1 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        test_path = self._GetTestFilePath(["another_file"])
        self._SkipIfPathNotExists(test_path)

        self._path_spec2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = os_file_io.OSFile(self._resolver_context, self._path_spec1)
        file_object.Open()

        self.assertEqual(file_object.get_size(), 116)

        # Try open without a path specification.
        with self.assertRaises(ValueError):
            file_object = os_file_io.OSFile(self._resolver_context, None)
            file_object.Open()

        # Try open with a path specification that has no location.
        test_path = self._GetTestFilePath(["password.txt"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec.location = None

        with self.assertRaises(errors.PathSpecError):
            file_object = os_file_io.OSFile(self._resolver_context, path_spec)
            file_object.Open()

        # Try open with a path specification that has a parent.
        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec.parent = self._path_spec2

        with self.assertRaises(errors.PathSpecError):
            file_object = os_file_io.OSFile(self._resolver_context, path_spec)
            file_object.Open()

    def testSeek(self):
        """Test the seek functionality."""
        file_object = os_file_io.OSFile(self._resolver_context, self._path_spec2)

        # Try seek without the file object being open.
        with self.assertRaises(OSError):
            file_object.seek(0, os.SEEK_SET)

        file_object.Open()

        self.assertEqual(file_object.get_size(), 22)

        file_object.seek(10)
        self.assertEqual(file_object.read(5), b"other")
        self.assertEqual(file_object.get_offset(), 15)

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"her f")

        file_object.seek(2, os.SEEK_CUR)
        self.assertEqual(file_object.read(2), b"e.")

        # Conforming to the POSIX seek the offset can exceed the file size
        # but reading will result in no data being returned.
        file_object.seek(300, os.SEEK_SET)
        self.assertEqual(file_object.get_offset(), 300)
        self.assertEqual(file_object.read(2), b"")

        with self.assertRaises(OSError):
            file_object.seek(-10, os.SEEK_SET)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

        with self.assertRaises(OSError):
            file_object.seek(10, 5)

        # On error the offset should not change.
        self.assertEqual(file_object.get_offset(), 300)

    def testRead(self):
        """Test the read functionality."""
        file_object = os_file_io.OSFile(self._resolver_context, self._path_spec1)

        # Try read without the file object being open.
        with self.assertRaises(OSError):
            file_object.read()

        file_object.Open()

        read_buffer = file_object.read()

        expected_buffer = (
            b"place,user,password\n"
            b"bank,joesmith,superrich\n"
            b"alarm system,-,1234\n"
            b"treasure chest,-,1111\n"
            b"uber secret laire,admin,admin\n"
        )

        self.assertEqual(read_buffer, expected_buffer)

        # TODO: add boundary scenarios.

    def testGetOffset(self):
        """Test the get offset functionality."""
        file_object = os_file_io.OSFile(self._resolver_context, self._path_spec1)

        # Try get_offset without the file object being open.
        with self.assertRaises(OSError):
            file_object.get_offset()

        file_object.Open()

        offset = file_object.get_offset()
        self.assertEqual(offset, 0)

    def testGetSize(self):
        """Test the get size functionality."""
        file_object = os_file_io.OSFile(self._resolver_context, self._path_spec1)

        # Try get_size without the file object being open.
        with self.assertRaises(OSError):
            file_object.get_size()

        file_object.Open()

        size = file_object.get_size()
        self.assertEqual(size, 116)

    def testOpenEdgeCasesAndDevices(self):
        """Tests mount point errors, device paths, access denied, and seek errors."""
        # Unsupported non-mount parent raises PathSpecError.
        test_path_spec = os_path_spec.OSPathSpec(location="/file1.txt")
        test_path_spec.parent = fake_path_spec.FakePathSpec(location="/")
        with self.assertRaises(errors.PathSpecError):
            os_file_io.OSFile(self._resolver_context, test_path_spec).Open()

        # Embedded NUL bytes in OS location raise PathSpecError (never truncated
        # into pysmdev/os.stat) and >64-bit seek raises OSError.
        nul_path_spec = os_path_spec.OSPathSpec(location="/dev/null\x00ignored")
        with self.assertRaises(errors.PathSpecError):
            os_file_io.OSFile(self._resolver_context, nul_path_spec).Open()

        seek_file = os_file_io.OSFile(self._resolver_context, self._path_spec1)
        seek_file.Open()
        try:
            with self.assertRaises(OSError):
                seek_file.seek(1 << 64, os.SEEK_SET)
            self.assertEqual(len(seek_file.read(1 << 64)), 116)
        finally:
            seek_file.close()

        # Missing mount point raises MountPointError.
        missing_mount = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="MISSING"
        )
        missing_mount_path_spec = os_path_spec.OSPathSpec(
            location="/file1.txt", parent=missing_mount
        )
        with self.assertRaises(errors.MountPointError):
            os_file_io.OSFile(self._resolver_context, missing_mount_path_spec).Open()

        # Non-OS mount point raises MountPointError.
        self._resolver_context.RegisterMountPoint(
            "FAKE", fake_path_spec.FakePathSpec(location="/")
        )
        try:
            test_mount = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="FAKE"
            )
            test_path_spec = os_path_spec.OSPathSpec(
                location="/file1.txt", parent=test_mount
            )
            with self.assertRaises(errors.MountPointError):
                os_file_io.OSFile(self._resolver_context, test_path_spec).Open()
        finally:
            self._resolver_context.DeregisterMountPoint("FAKE")

        # Mount point with trailing separator strips trailing separator.
        test_directory = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_directory)
        self._resolver_context.RegisterMountPoint(
            "TRAILING",
            os_path_spec.OSPathSpec(location=test_directory + os.path.sep),
        )
        try:
            trailing_mount = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="TRAILING"
            )
            trailing_path_spec = os_path_spec.OSPathSpec(
                location=f"{os.path.sep:s}file1.txt", parent=trailing_mount
            )
            trailing_file = os_file_io.OSFile(
                self._resolver_context, trailing_path_spec
            )
            trailing_file.Open()
            trailing_file.close()

            # Mount point traversal outside mount root raises AccessError.
            for escape_location in (
                f"{os.path.sep:s}..{os.path.sep:s}..{os.path.sep:s}etc"
                f"{os.path.sep:s}passwd",
                f"_sibling{os.path.sep:s}secret",
            ):
                escape_path_spec = os_path_spec.OSPathSpec(
                    location=escape_location, parent=trailing_mount
                )
                with self.assertRaises(errors.AccessError):
                    os_file_io.OSFile(self._resolver_context, escape_path_spec).Open()
        finally:
            self._resolver_context.DeregisterMountPoint("TRAILING")

        # Missing location raises PathSpecError.
        test_path_spec = os_path_spec.OSPathSpec(location="/tmp")
        test_path_spec.location = None
        with self.assertRaises(errors.PathSpecError):
            os_file_io.OSFile(self._resolver_context, test_path_spec).Open()

        # pysmdev access denied, device detection, and stat device fallback.
        def _RaiseAccessDenied(_location):
            """Raises OSError containing ' access denied '."""
            raise OSError("cannot open: access denied to device")

        def _RaiseOtherError(_location):
            """Raises generic OSError."""
            raise OSError("not a device")

        original_check_device = pysmdev.check_device
        original_handle = pysmdev.handle
        original_stat = os.stat
        try:
            pysmdev.check_device = _RaiseAccessDenied
            with self.assertRaises(errors.AccessError):
                os_file_io.OSFile(self._resolver_context, self._path_spec1).Open()

            pysmdev.check_device = _RaiseOtherError
            with self.assertRaises(OSError):
                os_file_io.OSFile(
                    self._resolver_context,
                    os_path_spec.OSPathSpec(location="/no/such/os/file"),
                ).Open()

            # Stat reports block device -> opens pysmdev.handle, chunks reads
            # above _MAXIMUM_READ_CHUNK_SIZE, and handles read(0).
            pysmdev.handle = _FakeSMDevHandle
            os.stat = lambda _location: types.SimpleNamespace(
                st_mode=stat.S_IFBLK | 0o600, st_size=0
            )
            device_file = os_file_io.OSFile(self._resolver_context, self._path_spec1)
            setattr(device_file, "_MAXIMUM_READ_CHUNK_SIZE", 64)
            device_file.Open()
            self.assertEqual(device_file.get_size(), 512)
            self.assertEqual(device_file.read(0), b"")
            device_data = device_file.read()
            self.assertEqual(len(device_data), 512)
            self.assertTrue(
                all(size <= 64 for size in device_file._file_object.read_sizes)
            )
            device_file.close()

            # Failed media_size during device _Open() closes the smdev handle.
            failed_handles = []

            class _FailMediaSizeHandle(_FakeSMDevHandle):
                """Fake handle whose media_size property raises OSError."""

                def __init__(self):
                    super().__init__()
                    failed_handles.append(self)

                @property
                def media_size(self):
                    """Raises OSError."""
                    raise OSError("device error")

            pysmdev.handle = _FailMediaSizeHandle
            with self.assertRaises(OSError):
                os_file_io.OSFile(self._resolver_context, self._path_spec1).Open()
            self.assertTrue(failed_handles[0].closed)
        finally:
            pysmdev.check_device = original_check_device
            pysmdev.handle = original_handle
            os.stat = original_stat

        # Regular OSFile.read() ignores stale/zero _size (for example /proc files).
        zero_size_file = os_file_io.OSFile(self._resolver_context, self._path_spec1)
        zero_size_file.Open()
        try:
            setattr(zero_size_file, "_size", 0)
            self.assertEqual(len(zero_size_file.read()), 116)
        finally:
            zero_size_file.close()

        # OSFileSystem.GetFileEntryByPathSpec marks OS root with IsRoot() == True.
        os_root_spec = os_path_spec.OSPathSpec(location=os.path.sep)
        os_root_entry = resolver.Resolver.OpenFileEntry(
            os_root_spec, resolver_context=self._resolver_context
        )
        self.assertIsNotNone(os_root_entry)
        self.assertTrue(os_root_entry.IsRoot())

        # Symlink inside mounted directory pointing outside raises AccessError,
        # and mounted RawFile does not bypass mount confinement.
        if hasattr(os, "symlink"):
            with tempfile.TemporaryDirectory(
                ignore_cleanup_errors=True
            ) as temp_directory:
                outside_file = os.path.join(temp_directory, "outside.txt")
                with open(outside_file, "wb") as handle:
                    handle.write(b"secret")

                mount_root = os.path.join(temp_directory, "mount_root")
                os.mkdir(mount_root)
                escape_link = os.path.join(mount_root, "escape.txt")
                try:
                    os.symlink(outside_file, escape_link)
                except (AttributeError, NotImplementedError, OSError):
                    return

                inside_raw = os.path.join(mount_root, "disk.raw")
                shutil.copyfile(self._GetTestFilePath(["password.txt"]), inside_raw)

                outside_backlink = os.path.join(temp_directory, "backlink.raw")
                os.symlink(inside_raw, outside_backlink)

                symlink_mount_root = os.path.join(temp_directory, "symlink_mount_root")
                os.symlink(mount_root, symlink_mount_root)

                # Set up <directory_symlink>/../<escape_link> confinement test.
                sub_dir = os.path.join(mount_root, "sub")
                safe_dir = os.path.join(mount_root, "safe")
                inner_dir = os.path.join(safe_dir, "inner")
                os.makedirs(sub_dir)
                os.makedirs(inner_dir)
                benign_file = os.path.join(safe_dir, "benign.txt")
                with open(benign_file, "wb") as handle:
                    handle.write(b"benign")
                os.symlink(outside_file, os.path.join(sub_dir, "escape_link"))
                os.symlink(inner_dir, os.path.join(sub_dir, "deep"))
                os.symlink(benign_file, os.path.join(safe_dir, "escape_link"))
                os.symlink(benign_file, os.path.join(safe_dir, "chain_b"))
                os.symlink(
                    os.path.join(safe_dir, "chain_b"),
                    os.path.join(safe_dir, "chain_a"),
                )

                mount_context = context.Context()
                mount_context.RegisterMountPoint(
                    "SANDBOX", os_path_spec.OSPathSpec(location=mount_root)
                )
                mount_context.RegisterMountPoint(
                    "DIRECT_RAW", os_path_spec.OSPathSpec(location=inside_raw)
                )
                mount_context.RegisterMountPoint(
                    "SYMLINK_MOUNT",
                    os_path_spec.OSPathSpec(location=symlink_mount_root),
                )
                try:
                    symlink_mount_spec = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_MOUNT, identifier="SYMLINK_MOUNT"
                    )
                    symlink_root_spec = os_path_spec.OSPathSpec(
                        location=os.path.sep, parent=symlink_mount_spec
                    )
                    resolved_root = resolver.Resolver.ResolveMountPoint(
                        symlink_root_spec, resolver_context=mount_context
                    )
                    self.assertEqual(
                        resolved_root.location, os.path.realpath(mount_root)
                    )

                    mount_spec = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_MOUNT, identifier="SANDBOX"
                    )
                    symlink_spec = os_path_spec.OSPathSpec(
                        location=f"{os.path.sep:s}escape.txt", parent=mount_spec
                    )
                    with self.assertRaises(errors.AccessError):
                        os_file_io.OSFile(mount_context, symlink_spec).Open()

                    with self.assertRaises(errors.AccessError):
                        resolver.Resolver.OpenFileEntry(
                            symlink_spec, resolver_context=mount_context
                        )

                    # <directory_symlink>/../<escape_link> resolves via real parent
                    # to /safe/benign.txt, never lexically to /sub/escape_link.
                    tricky_spec = os_path_spec.OSPathSpec(
                        location=(
                            f"{os.path.sep:s}sub{os.path.sep:s}deep"
                            f"{os.path.sep:s}..{os.path.sep:s}escape_link"
                        ),
                        parent=mount_spec,
                    )
                    tricky_file = os_file_io.OSFile(mount_context, tricky_spec)
                    tricky_file.Open()
                    try:
                        self.assertEqual(tricky_file.read(), b"benign")
                    finally:
                        tricky_file.close()

                    # Simulate Windows ntpath.realpath() calling normpath() first.
                    original_resolver_windows = resolver.Resolver._OS_IS_WINDOWS
                    original_realpath = os.path.realpath
                    resolver.Resolver._OS_IS_WINDOWS = True
                    os.path.realpath = lambda path: original_realpath(
                        os.path.normpath(path)
                    )
                    try:
                        win_tricky_file = os_file_io.OSFile(mount_context, tricky_spec)
                        win_tricky_file.Open()
                        try:
                            self.assertEqual(win_tricky_file.read(), b"benign")
                        finally:
                            win_tricky_file.close()
                    finally:
                        resolver.Resolver._OS_IS_WINDOWS = original_resolver_windows
                        os.path.realpath = original_realpath

                    # Direct MountPathSpec parent works with RawFile.
                    direct_mount = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_MOUNT, identifier="DIRECT_RAW"
                    )
                    direct_raw = raw_file_io.RawFile(
                        mount_context,
                        path_spec_factory.Factory.NewPathSpec(
                            definitions.TYPE_INDICATOR_RAW, parent=direct_mount
                        ),
                    )
                    direct_raw.Open()
                    try:
                        self.assertEqual(direct_raw.get_size(), 116)
                    finally:
                        direct_raw.close()

                    # Symlink outside the mount root that points back inside must
                    # still be rejected with AccessError.
                    backlink_spec = os_path_spec.OSPathSpec(
                        location=f"{os.path.sep:s}..{os.path.sep:s}backlink.raw",
                        parent=mount_spec,
                    )
                    with self.assertRaises(errors.AccessError):
                        os_file_io.OSFile(mount_context, backlink_spec).Open()
                    with self.assertRaises(errors.AccessError):
                        resolver.Resolver.OpenFileEntry(
                            backlink_spec, resolver_context=mount_context
                        )

                    mounted_raw_parent = os_path_spec.OSPathSpec(
                        location=f"{os.path.sep:s}disk.raw", parent=mount_spec
                    )
                    raw_spec = path_spec_factory.Factory.NewPathSpec(
                        definitions.TYPE_INDICATOR_RAW, parent=mounted_raw_parent
                    )
                    raw_file = raw_file_io.RawFile(mount_context, raw_spec)
                    raw_file.Open()
                    try:
                        self.assertEqual(raw_file.get_size(), 116)
                    finally:
                        raw_file.close()

                    # Mounted OS directory preserves mount confinement during traversal.
                    mount_root_spec = os_path_spec.OSPathSpec(
                        location=os.path.sep, parent=mount_spec
                    )
                    mount_root_entry = resolver.Resolver.OpenFileEntry(
                        mount_root_spec, resolver_context=mount_context
                    )
                    self.assertIsNotNone(mount_root_entry)
                    self.assertTrue(mount_root_entry.IsRoot())
                    self.assertIsNone(mount_root_entry.GetParentFileEntry())

                    sub_entries_by_name = {
                        entry.name: entry for entry in mount_root_entry.sub_file_entries
                    }
                    self.assertIn("escape.txt", sub_entries_by_name)
                    self.assertIn("sub", sub_entries_by_name)

                    sub_entry = sub_entries_by_name["sub"]
                    self.assertEqual(
                        sub_entry.path_spec.parent.type_indicator,
                        definitions.TYPE_INDICATOR_MOUNT,
                    )
                    sub_parent = sub_entry.GetParentFileEntry()
                    self.assertIsNotNone(sub_parent)
                    self.assertTrue(sub_parent.IsRoot())

                    escape_entry = sub_entries_by_name["escape.txt"]
                    self.assertTrue(escape_entry.IsLink())
                    with self.assertRaises(errors.AccessError):
                        escape_entry.GetFileObject()
                    with self.assertRaises(errors.AccessError):
                        escape_entry.GetLinkedFileEntry()

                    # Nested MountPathSpec preserves OS mount confinement.
                    mount_context.RegisterMountPoint(
                        "SUB_ALIAS",
                        os_path_spec.OSPathSpec(
                            location=f"{os.path.sep:s}sub", parent=mount_spec
                        ),
                    )
                    try:
                        sub_alias_spec = path_spec_factory.Factory.NewPathSpec(
                            definitions.TYPE_INDICATOR_MOUNT, identifier="SUB_ALIAS"
                        )
                        sub_alias_entry = resolver.Resolver.OpenFileEntry(
                            sub_alias_spec, resolver_context=mount_context
                        )
                        self.assertIsNotNone(sub_alias_entry)
                        self.assertTrue(sub_alias_entry.GetParentFileEntry().IsRoot())
                    finally:
                        mount_context.DeregisterMountPoint("SUB_ALIAS")

                    # Direct OSDirectory with mounted OSPathSpec resolves mount.
                    direct_os_fs = resolver.Resolver.OpenFileSystem(
                        os_path_spec.OSPathSpec(location=mount_root),
                        resolver_context=mount_context,
                    )
                    direct_dir = os_directory.OSDirectory(
                        direct_os_fs,
                        os_path_spec.OSPathSpec(
                            location=f"{os.path.sep:s}safe", parent=mount_spec
                        ),
                    )
                    direct_names = [
                        os.path.basename(spec.location) for spec in direct_dir.entries
                    ]
                    self.assertIn("benign.txt", direct_names)

                    # Chained symlinks inside mount advance 1 hop and avoid host path.
                    chain_a_entry = resolver.Resolver.OpenFileEntry(
                        os_path_spec.OSPathSpec(
                            location=f"{os.path.sep:s}safe{os.path.sep:s}chain_a",
                            parent=mount_spec,
                        ),
                        resolver_context=mount_context,
                    )
                    self.assertEqual(
                        chain_a_entry.link,
                        f"{os.path.sep:s}safe{os.path.sep:s}chain_b",
                    )
                    hop_entry = chain_a_entry.GetLinkedFileEntry()
                    self.assertEqual(hop_entry.name, "chain_b")
                    final_entry = hop_entry.GetLinkedFileEntry()
                    self.assertEqual(final_entry.name, "benign.txt")

                    # Symlinked directory + ".." resolves canonical non-root entry.
                    dotdot_entry = resolver.Resolver.OpenFileEntry(
                        os_path_spec.OSPathSpec(
                            location=(
                                f"{os.path.sep:s}sub{os.path.sep:s}deep"
                                f"{os.path.sep:s}.."
                            ),
                            parent=mount_spec,
                        ),
                        resolver_context=mount_context,
                    )
                    self.assertFalse(dotdot_entry.IsRoot())
                    self.assertEqual(dotdot_entry.name, "safe")
                    self.assertTrue(dotdot_entry.GetParentFileEntry().IsRoot())

                    # POSIX FIFO raises OSError immediately instead of blocking.
                    if hasattr(os, "mkfifo"):
                        fifo_path = os.path.join(temp_directory, "test.fifo")
                        os.mkfifo(fifo_path)
                        with self.assertRaises(OSError):
                            os_file_io.OSFile(
                                mount_context,
                                os_path_spec.OSPathSpec(location=fifo_path),
                            ).Open()
                finally:
                    mount_context.DeregisterMountPoint("SANDBOX")
                    mount_context.DeregisterMountPoint("DIRECT_RAW")
                    mount_context.DeregisterMountPoint("SYMLINK_MOUNT")

    def testOpenReadBufferSize(self):
        """Tests that OSFile opens regular files with the pinned read buffer size."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        file_object = os_file_io.OSFile(self._resolver_context, path_spec)
        file_object.Open()

        self.assertEqual(len(file_object.read(1)), 1)
        self.assertEqual(
            file_object._file_object.raw.tell(), os_file_io.OSFile._READ_BUFFER_SIZE
        )
        self.assertEqual(os_file_io.OSFile._READ_BUFFER_SIZE, 4096)


if __name__ == "__main__":
    unittest.main()
