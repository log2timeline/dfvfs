#!/usr/bin/env python3
"""Tests for the resolver context object."""

import platform
import unittest

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class ContextTest(shared_test_lib.BaseTestCase):
    """Tests for the resolver context object."""

    # pylint: disable=protected-access

    def testCacheFileObject(self):
        """Tests the cache file-like object functionality."""
        resolver_context = context.Context()

        self.assertEqual(len(resolver_context._file_object_cache), 0)

        path_spec = fake_path_spec.FakePathSpec(location="/empty.txt")
        file_object = fake_file_io.FakeFile(resolver_context, path_spec, b"")

        resolver_context.CacheFileObject(path_spec, file_object)
        self.assertEqual(len(resolver_context._file_object_cache), 1)

        cached_object = resolver_context.GetFileObject(path_spec)
        self.assertEqual(cached_object, file_object)

        with self.assertRaises(KeyError):
            resolver_context.CacheFileObject(path_spec, file_object)

        resolver_context.Empty()
        self.assertIsNone(resolver_context.GetFileObject(path_spec))

    def testCacheFileSystem(self):
        """Tests the cache file system object functionality."""
        resolver_context = context.Context()

        self.assertEqual(len(resolver_context._file_system_cache), 0)

        path_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, path_spec)

        resolver_context.CacheFileSystem(path_spec, file_system)
        self.assertEqual(len(resolver_context._file_system_cache), 1)

        cached_object = resolver_context.GetFileSystem(path_spec)
        self.assertEqual(cached_object, file_system)

        with self.assertRaises(KeyError):
            resolver_context.CacheFileSystem(path_spec, file_system)

        # Distinct DataRange / SQLiteBlob file systems on the same parent do
        # not collide in the file system cache.
        parent_spec = fake_path_spec.FakePathSpec(location="/disk.raw")
        range_spec_1 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=parent_spec,
            range_offset=10,
            range_size=20,
        )
        range_spec_2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_DATA_RANGE,
            parent=parent_spec,
            range_offset=50,
            range_size=30,
        )
        self.assertNotEqual(
            resolver_context._GetFileSystemCacheIdentifier(range_spec_1),
            resolver_context._GetFileSystemCacheIdentifier(range_spec_2),
        )

        # Distinct filenames with embedded newlines do not collide in cache.
        injected_spec = fake_path_spec.FakePathSpec(
            location="/foo\ntype: FAKE, location: /bar"
        )
        nested_spec = fake_path_spec.FakePathSpec(location="/bar")
        nested_spec.parent = fake_path_spec.FakePathSpec(location="/foo")
        file_object_1 = fake_file_io.FakeFile(resolver_context, injected_spec, b"1")
        file_object_2 = fake_file_io.FakeFile(resolver_context, nested_spec, b"2")
        resolver_context.CacheFileObject(injected_spec, file_object_1)
        resolver_context.CacheFileObject(nested_spec, file_object_2)
        self.assertIs(resolver_context.GetFileObject(injected_spec), file_object_1)
        self.assertIs(resolver_context.GetFileObject(nested_spec), file_object_2)

        # Distinct Keramics images do not collide in the file system cache.
        keramics_spec_1 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_KERAMICS, location="OS:/img1.raw|EXT:/a.txt"
        )
        keramics_spec_2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_KERAMICS, location="OS:/img2.raw|EXT:/a.txt"
        )
        self.assertNotEqual(
            resolver_context._GetFileSystemCacheIdentifier(keramics_spec_1),
            resolver_context._GetFileSystemCacheIdentifier(keramics_spec_2),
        )

        # EncryptedStreamPathSpecs with distinct cipher_mode/key/IV do not collide
        # in the file object or file system caches.
        enc_spec_cbc = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=b"0123456789abcdef",
            key=b"0123456789abcdef",
            parent=parent_spec,
        )
        enc_spec_ecb = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=definitions.ENCRYPTION_MODE_ECB,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            key=b"0123456789abcdef",
            parent=parent_spec,
        )
        enc_spec_key2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=definitions.ENCRYPTION_MODE_CBC,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=b"0123456789abcdef",
            key=b"fedcba9876543210",
            parent=parent_spec,
        )
        self.assertNotEqual(
            resolver_context._GetFileSystemCacheIdentifier(enc_spec_cbc),
            resolver_context._GetFileSystemCacheIdentifier(enc_spec_ecb),
        )
        self.assertNotEqual(
            resolver_context._GetFileObjectCacheIdentifier(enc_spec_cbc),
            resolver_context._GetFileObjectCacheIdentifier(enc_spec_key2),
        )
        self.assertNotEqual(
            resolver_context._GetFileSystemCacheIdentifier(enc_spec_cbc),
            resolver_context._GetFileSystemCacheIdentifier(enc_spec_key2),
        )

        # Inline credentials on BDE, LUKSDE, and CS path specs produce distinct
        # cache identifiers from un-credentialed path specs.
        for type_indicator, credential_kwargs in (
            (definitions.TYPE_INDICATOR_BDE, {"password": "secret"}),
            (definitions.TYPE_INDICATOR_LUKSDE, {"password": "secret"}),
            (
                definitions.TYPE_INDICATOR_CS,
                {"encrypted_root_plist": "/p.plist", "location": "/cs1"},
            ),
        ):
            base_kwargs = {"parent": parent_spec}
            if type_indicator == definitions.TYPE_INDICATOR_CS:
                base_kwargs["location"] = "/cs1"
            locked_spec = path_spec_factory.Factory.NewPathSpec(
                type_indicator, **base_kwargs
            )
            unlocked_spec = path_spec_factory.Factory.NewPathSpec(
                type_indicator, parent=parent_spec, **credential_kwargs
            )
            self.assertNotEqual(
                resolver_context._GetFileObjectCacheIdentifier(locked_spec),
                resolver_context._GetFileObjectCacheIdentifier(unlocked_spec),
            )
            self.assertNotEqual(
                resolver_context._GetFileSystemCacheIdentifier(locked_spec),
                resolver_context._GetFileSystemCacheIdentifier(unlocked_spec),
            )

        # KeyChain credentials also differentiate cache identifiers.
        cs_keychain_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_CS, location="/cs1", parent=parent_spec
        )
        before_fs_key = resolver_context._GetFileSystemCacheIdentifier(cs_keychain_spec)
        resolver.Resolver.key_chain.SetCredential(
            cs_keychain_spec, "encrypted_root_plist", "/tmp/plist"
        )
        try:
            after_fs_key = resolver_context._GetFileSystemCacheIdentifier(
                cs_keychain_spec
            )
            self.assertNotEqual(before_fs_key, after_fs_key)
        finally:
            resolver.Resolver.key_chain.Empty()

        # Empty inline credential string ("") falls back to key_chain, so
        # setting/clearing key_chain changes the cache identifier.
        empty_pwd_bde_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=parent_spec, password=""
        )
        before_empty_pwd_file_object = resolver_context._GetFileObjectCacheIdentifier(
            empty_pwd_bde_spec
        )
        before_empty_pwd_fs = resolver_context._GetFileSystemCacheIdentifier(
            empty_pwd_bde_spec
        )
        resolver.Resolver.key_chain.SetCredential(
            empty_pwd_bde_spec, "password", "bde-secret"
        )
        try:
            self.assertNotEqual(
                before_empty_pwd_file_object,
                resolver_context._GetFileObjectCacheIdentifier(empty_pwd_bde_spec),
            )
            self.assertNotEqual(
                before_empty_pwd_fs,
                resolver_context._GetFileSystemCacheIdentifier(empty_pwd_bde_spec),
            )
        finally:
            resolver.Resolver.key_chain.Empty()

        # APFS_CONTAINER keychain credentials differentiate cache identifiers.
        apfs_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS_CONTAINER,
            location="/apfs1",
            parent=parent_spec,
        )
        before_apfs_file_object = resolver_context._GetFileObjectCacheIdentifier(
            apfs_spec
        )
        before_apfs_fs = resolver_context._GetFileSystemCacheIdentifier(apfs_spec)
        resolver.Resolver.key_chain.SetCredential(apfs_spec, "password", "apfs-secret")
        try:
            self.assertNotEqual(
                before_apfs_file_object,
                resolver_context._GetFileObjectCacheIdentifier(apfs_spec),
            )
            self.assertNotEqual(
                before_apfs_fs,
                resolver_context._GetFileSystemCacheIdentifier(apfs_spec),
            )
        finally:
            resolver.Resolver.key_chain.Empty()

        # ENCRYPTED_STREAM keychain cipher_mode differentiates cache identifiers.
        enc_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            parent=parent_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            enc_spec, "cipher_mode", definitions.ENCRYPTION_MODE_CBC
        )
        try:
            cbc_file_object = resolver_context._GetFileObjectCacheIdentifier(enc_spec)
            cbc_fs = resolver_context._GetFileSystemCacheIdentifier(enc_spec)
            resolver.Resolver.key_chain.SetCredential(
                enc_spec, "cipher_mode", definitions.ENCRYPTION_MODE_CFB
            )
            self.assertNotEqual(
                cbc_file_object,
                resolver_context._GetFileObjectCacheIdentifier(enc_spec),
            )
            self.assertNotEqual(
                cbc_fs, resolver_context._GetFileSystemCacheIdentifier(enc_spec)
            )
        finally:
            resolver.Resolver.key_chain.Empty()

        # EncryptedStreamPathSpec GetOwnComparableKey prevents delimiter collision.
        enc_collision_1 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode="a",
            encryption_method="b, encryption_method: c",
            parent=parent_spec,
        )
        enc_collision_2 = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode="a, encryption_method: b",
            encryption_method="c",
            parent=parent_spec,
        )
        self.assertNotEqual(enc_collision_1, enc_collision_2)
        self.assertNotEqual(
            resolver_context._GetFileObjectCacheIdentifier(enc_collision_1),
            resolver_context._GetFileObjectCacheIdentifier(enc_collision_2),
        )

        # Empty cipher_mode and empty inline credentials normalize consistently
        # with None in both file object and file system cache identifiers.
        enc_mode_none = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=None,
            encryption_method=definitions.ENCRYPTION_METHOD_RC4,
            parent=parent_spec,
        )
        enc_mode_empty = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode="",
            encryption_method=definitions.ENCRYPTION_METHOD_RC4,
            parent=parent_spec,
        )
        self.assertEqual(
            resolver_context._GetFileObjectCacheIdentifier(enc_mode_none),
            resolver_context._GetFileObjectCacheIdentifier(enc_mode_empty),
        )
        self.assertEqual(
            resolver_context._GetFileSystemCacheIdentifier(enc_mode_none),
            resolver_context._GetFileSystemCacheIdentifier(enc_mode_empty),
        )

        # Credential digests distinguish str vs bytes and do not leak raw repr
        # of arbitrary objects into cache identifiers or KeyError messages.
        bde_str_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=parent_spec, password="secret"
        )
        bde_bytes_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=parent_spec, password=b"secret"
        )
        self.assertNotEqual(
            resolver_context._GetCredentialDigest(bde_str_spec),
            resolver_context._GetCredentialDigest(bde_bytes_spec),
        )

        class _SecretObject:
            """Custom object whose repr contains a secret marker."""

            def __repr__(self):
                return "SUPER_SECRET_MARKER"

        bde_obj_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE,
            parent=parent_spec,
            password=_SecretObject(),
        )
        self.assertNotIn(
            "SUPER_SECRET_MARKER",
            repr(resolver_context._GetCredentialDigest(bde_obj_spec)),
        )

        # Deep PathSpec chains do not raise RecursionError in Context caching
        # or mount-point cache invalidation.
        deep_spec = fake_path_spec.FakePathSpec(location="/deep")
        for _ in range(600):
            deep_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW, parent=deep_spec
            )
        deep_io = fake_file_io.FakeFile(resolver_context, deep_spec, b"deep")
        resolver_context.CacheFileObject(deep_spec, deep_io)
        resolver_context.RegisterMountPoint("DEEP_MNT", parent_spec)
        resolver_context.DeregisterMountPoint("DEEP_MNT")
        self.assertIs(resolver_context.GetFileObject(deep_spec), deep_io)

    def testMountPointErrors(self):
        """Tests RegisterMountPoint and DeregisterMountPoint error paths."""
        resolver_context = context.Context()
        path_spec = fake_path_spec.FakePathSpec(location="/")

        with self.assertRaises(KeyError):
            resolver_context.DeregisterMountPoint("missing")

        resolver_context.RegisterMountPoint("m1", path_spec)
        with self.assertRaises(KeyError):
            resolver_context.RegisterMountPoint("m1", path_spec)

        resolver_context.DeregisterMountPoint("m1")

    def testResolverErrors(self):
        """Tests Resolver.OpenFileObject and OpenFileSystem error paths."""
        resolver_context = context.Context()

        with self.assertRaises(TypeError):
            resolver.Resolver.OpenFileObject("not_a_path_spec")

        with self.assertRaises(TypeError):
            resolver.Resolver.OpenFileSystem("not_a_path_spec")

        # Mount path spec with parent raises PathSpecError.
        parent_path_spec = fake_path_spec.FakePathSpec(location="/")
        mount_with_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="C"
        )
        mount_with_parent.parent = parent_path_spec

        with self.assertRaises(errors.PathSpecError):
            resolver.Resolver.OpenFileObject(
                mount_with_parent, resolver_context=resolver_context
            )
        with self.assertRaises(errors.PathSpecError):
            resolver.Resolver.OpenFileSystem(
                mount_with_parent, resolver_context=resolver_context
            )

        # Mount path spec without identifier raises PathSpecError.
        mount_no_identifier = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="C"
        )
        mount_no_identifier.identifier = None

        with self.assertRaises(errors.PathSpecError):
            resolver.Resolver.OpenFileObject(
                mount_no_identifier, resolver_context=resolver_context
            )
        with self.assertRaises(errors.PathSpecError):
            resolver.Resolver.OpenFileSystem(
                mount_no_identifier, resolver_context=resolver_context
            )

        # Mount path spec pointing to missing mount point in OpenFileSystem.
        missing_mount = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="MISSING"
        )
        with self.assertRaises(errors.MountPointError):
            resolver.Resolver.OpenFileSystem(
                missing_mount, resolver_context=resolver_context
            )

        # Valid mount path spec resolved in OpenFileSystem.
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)
        os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        resolver_context.RegisterMountPoint("OSDIR", os_path_spec)
        try:
            valid_mount = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="OSDIR"
            )
            file_system = resolver.Resolver.OpenFileSystem(
                valid_mount, resolver_context=resolver_context
            )
            self.assertIsNotNone(file_system)
        finally:
            resolver_context.DeregisterMountPoint("OSDIR")

    def testGetMountPoint(self):
        """Tests the GetMountPoint function."""
        test_path = self._GetTestFilePath(["ext2.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_qcow_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=test_os_path_spec
        )

        resolver_context = context.Context()
        resolver_context.RegisterMountPoint("C", test_qcow_path_spec)

        try:
            mount_point_path_spec = resolver_context.GetMountPoint("C")
            self.assertEqual(mount_point_path_spec, test_qcow_path_spec)

            mount_point_path_spec = resolver_context.GetMountPoint("D")
            self.assertIsNone(mount_point_path_spec)

        finally:
            resolver_context.DeregisterMountPoint("C")

    def testOpenFileObjectOnDirectory(self):
        """Tests mount point resolving on a directory."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )

        resolver_context = context.Context()
        resolver_context.RegisterMountPoint("testdir_os", test_os_path_spec)

        if platform.system() == "Windows":
            test_mounted_location = "\\file1.txt"
        else:
            test_mounted_location = "/file1.txt"

        try:
            parent_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="testdir_os"
            )
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location=test_mounted_location,
                parent=parent_path_spec,
            )
            file_object = resolver.Resolver.OpenFileObject(
                path_spec, resolver_context=resolver_context
            )

            self.assertIsNotNone(file_object)
            self.assertEqual(file_object.get_size(), 6)

            # Resolver.OpenFileEntry also supports OSPathSpec parented by MountPathSpec.
            file_entry = resolver.Resolver.OpenFileEntry(
                path_spec, resolver_context=resolver_context
            )
            self.assertIsNotNone(file_entry)
            self.assertEqual(file_entry.name, "file1.txt")

            # Chained mount points resolve; circular mount points raise MountPointError.
            resolver_context.RegisterMountPoint("alias", parent_path_spec)
            try:
                chained_mount = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_MOUNT, identifier="alias"
                )
                chained_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS,
                    location=test_mounted_location,
                    parent=chained_mount,
                )
                chained_obj = resolver.Resolver.OpenFileObject(
                    chained_spec, resolver_context=resolver_context
                )
                self.assertEqual(chained_obj.get_size(), 6)
            finally:
                resolver_context.DeregisterMountPoint("alias")

            loop_a = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="LOOP_A"
            )
            loop_b = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="LOOP_B"
            )
            resolver_context.RegisterMountPoint("LOOP_A", loop_b)
            resolver_context.RegisterMountPoint("LOOP_B", loop_a)
            try:
                with self.assertRaises(errors.MountPointError):
                    resolver.Resolver.OpenFileObject(
                        loop_a, resolver_context=resolver_context
                    )
            finally:
                resolver_context.DeregisterMountPoint("LOOP_A")
                resolver_context.DeregisterMountPoint("LOOP_B")

            # Circular OSPathSpec(parent=MountPathSpec) mount raises MountPointError.
            os_loop_mount = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="OS_LOOP"
            )
            os_loop_target = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS,
                location="/sub",
                parent=os_loop_mount,
            )
            resolver_context.RegisterMountPoint("OS_LOOP", os_loop_target)
            try:
                with self.assertRaises(errors.MountPointError):
                    resolver.Resolver.OpenFileObject(
                        os_loop_mount, resolver_context=resolver_context
                    )
            finally:
                resolver_context.DeregisterMountPoint("OS_LOOP")

        finally:
            resolver_context.DeregisterMountPoint("testdir_os")

        # Re-registering a mount point to a new target must not return stale cached IO.
        file_1_path = self._GetTestFilePath(["password.txt"])
        file_2_path = self._GetTestFilePath(["another_file"])
        self._SkipIfPathNotExists(file_1_path)
        self._SkipIfPathNotExists(file_2_path)

        rebind_context = context.Context()
        rebind_context.RegisterMountPoint(
            "REBIND",
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=file_1_path
            ),
        )
        mount_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_MOUNT, identifier="REBIND"
        )
        first_object = resolver.Resolver.OpenFileObject(
            mount_spec, resolver_context=rebind_context
        )
        self.assertEqual(first_object.get_size(), 116)

        rebind_context.DeregisterMountPoint("REBIND")
        rebind_context.RegisterMountPoint(
            "REBIND",
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=file_2_path
            ),
        )
        try:
            second_object = resolver.Resolver.OpenFileObject(
                mount_spec, resolver_context=rebind_context
            )
            self.assertIsNot(first_object, second_object)
            self.assertEqual(second_object.get_size(), 22)
        finally:
            rebind_context.DeregisterMountPoint("REBIND")

    def testOpenFileObjectOnImage(self):
        """Tests mount point resolving on a storage media image."""
        test_path = self._GetTestFilePath(["ext2.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_qcow_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=test_os_path_spec
        )

        resolver_context = context.Context()
        resolver_context.RegisterMountPoint("C", test_qcow_path_spec)

        try:
            parent_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="C"
            )
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.PREFERRED_EXT_BACK_END,
                location="/passwords.txt",
                parent=parent_path_spec,
            )
            file_object = resolver.Resolver.OpenFileObject(
                path_spec, resolver_context=resolver_context
            )

            self.assertIsNotNone(file_object)
            self.assertEqual(file_object.get_size(), 116)

            parent_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_MOUNT, identifier="D"
            )
            path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.PREFERRED_EXT_BACK_END,
                location="/passwords.txt",
                parent=parent_path_spec,
            )

            with self.assertRaises(errors.MountPointError):
                file_object = resolver.Resolver.OpenFileObject(
                    path_spec, resolver_context=resolver_context
                )

        finally:
            resolver_context.DeregisterMountPoint("C")

        # Deep PathSpec chains do not raise RecursionError in Context caching,
        # and circular PathSpec parent references raise ValueError.
        deep_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/deep"
        )
        for _ in range(1100):
            deep_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW, parent=deep_spec
            )
        self.assertIsNone(resolver_context.GetFileObject(deep_spec))
        self.assertIsNone(resolver_context.GetFileSystem(deep_spec))

        cyclic_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location="/cyclic"
        )
        cyclic_spec.parent = cyclic_spec
        with self.assertRaises(ValueError):
            resolver_context.GetFileObject(cyclic_spec)


if __name__ == "__main__":
    unittest.main()
