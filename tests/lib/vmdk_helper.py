#!/usr/bin/env python3
"""Tests for the helper functions for VMDK image support."""

import types
import unittest

import pyvmdk

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import vmdk_helper
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import context
from dfvfs.resolver import resolver
from dfvfs.vfs import fake_file_system

from tests import test_lib as shared_test_lib


class TestVMDKHandle:
    """VMDK handle for testing.

    Attributes:
      parent_content_identifier (int): content identifier of the parent image.
      parent_filename (str): filename hint of the parent image.
    """

    def __init__(self, parent_content_identifier=None, parent_filename=None):
        """Initializes a VMDK handle for testing.

        Args:
          parent_content_identifier (Optional[int]): content identifier of
              the parent image.
          parent_filename (Optional[str]): filename hint of the parent image.
        """
        super().__init__()
        self.parent_content_identifier = parent_content_identifier
        self.parent_filename = parent_filename


class _FakeVMDKHandle:
    """Fake pyvmdk handle for testing helper paths."""

    handle_configs = {}

    def __init__(self):
        self.closed = False
        self.content_identifier = 0x11111111
        self.disk_type = pyvmdk.disk_types.MONOLITHIC_SPARSE
        self.extent_descriptors = []
        self.number_of_extents = 0
        self.parent_content_identifier = vmdk_helper.NO_PARENT_CONTENT_IDENTIFIER
        self.parent_filename = None
        self.parent_set = None

    # Note: that the following functions do not follow the style guide
    # because they are part of the pyvmdk handle interface.
    # pylint: disable=invalid-name

    def open_file_object(self, file_object):
        """Configures handle from file_object data."""
        data = file_object.read()
        configuration = self.handle_configs[data]
        for attribute, value in configuration.items():
            setattr(self, attribute, value)

    def open_extent_data_files_as_file_objects(self, _file_objects):
        """No-op extent open."""

    def set_parent(self, parent_handle):
        """Records parent handle."""
        self.parent_set = parent_handle

    def close(self):
        """Marks handle closed."""
        self.closed = True


class VMDKHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the helper functions for VMDK image support."""

    # pylint: disable=protected-access

    def testVMDKGetParentFilename(self):
        """Tests the VMDKGetParentFilename function."""
        for parent_filename, expected_parent_filename in (
            ("ext2.vmdk", "ext2.vmdk"),
            ("/images/ext2.vmdk", "ext2.vmdk"),
            ("..\\images\\ext2.vmdk", "ext2.vmdk"),
        ):
            vmdk_handle = TestVMDKHandle(parent_filename=parent_filename)
            self.assertEqual(
                vmdk_helper.VMDKGetParentFilename(vmdk_handle),
                expected_parent_filename,
            )

        for parent_filename in (None, "", ".", "..", "/images/", "C:ext2.vmdk"):
            vmdk_handle = TestVMDKHandle(parent_filename=parent_filename)
            with self.assertRaises(OSError):
                vmdk_helper.VMDKGetParentFilename(vmdk_handle)

    def testVMDKHasParentImage(self):
        """Tests the VMDKHasParentImage function."""
        vmdk_handle = TestVMDKHandle(
            parent_filename="ext2.vmdk", parent_content_identifier=0x12345678
        )
        self.assertTrue(vmdk_helper.VMDKHasParentImage(vmdk_handle))

        vmdk_handle = TestVMDKHandle(
            parent_filename="ext2.vmdk",
            parent_content_identifier=vmdk_helper.NO_PARENT_CONTENT_IDENTIFIER,
        )
        self.assertFalse(vmdk_helper.VMDKHasParentImage(vmdk_handle))

        vmdk_handle = TestVMDKHandle(parent_content_identifier=0x12345678)
        self.assertFalse(vmdk_helper.VMDKHasParentImage(vmdk_handle))

    def testVMDKOpenHandleAndParentImages(self):
        """Tests VMDKOpenHandle and VMDKOpenParentImages edge and error paths."""
        resolver_context = context.Context()
        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        file_system = fake_file_system.FakeFileSystem(resolver_context, root_path_spec)
        file_system.AddFileEntry("/child.vmdk", file_data=b"child")
        file_system.AddFileEntry("/parent.vmdk", file_data=b"parent")
        file_system.AddFileEntry("/child-flat.vmdk", file_data=b"flat")

        # Missing location raises PathSpecError.
        test_path_spec = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_OS
        )
        with self.assertRaises(errors.PathSpecError):
            vmdk_helper.VMDKOpenHandle(resolver_context, file_system, test_path_spec)

        # Fake pyvmdk handle to exercise extent resolution and parent chain errors.
        handle_configs = {}
        _FakeVMDKHandle.handle_configs = handle_configs

        child_path_spec = fake_path_spec.FakePathSpec(location="/child.vmdk")
        nested_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK,
            location="/child.vmdk",
            parent=root_path_spec,
        )
        original_handle = pyvmdk.handle
        original_open_file_object = resolver.Resolver.OpenFileObject
        try:
            pyvmdk.handle = _FakeVMDKHandle
            resolver.Resolver.OpenFileObject = classmethod(
                lambda _cls, path_spec, resolver_context=None: (
                    file_system.GetFileObjectByPathSpec(
                        fake_path_spec.FakePathSpec(location=path_spec.location)
                    )
                )
            )

            # 1) Renamed monolithic sparse VMDK (extent file missing -> falls back
            #    to path_spec) and nested path_spec with parent.
            handle_configs[b"child"] = {
                "extent_descriptors": [
                    types.SimpleNamespace(
                        filename="renamed.vmdk", type=pyvmdk.extent_types.SPARSE
                    )
                ],
                "number_of_extents": 1,
                "disk_type": pyvmdk.disk_types.MONOLITHIC_SPARSE,
            }
            setattr(file_system, "FileEntryExistsByPathSpec", lambda _path_spec: False)
            handle = vmdk_helper.VMDKOpenHandle(
                resolver_context, file_system, nested_path_spec
            )
            self.assertIsNotNone(handle)

            # 2) Missing extent with >1 extents -> OSError.
            handle_configs[b"child"]["number_of_extents"] = 2
            with self.assertRaises(OSError):
                vmdk_helper.VMDKOpenHandle(
                    resolver_context, file_system, child_path_spec
                )

            # 3) Missing extent with non-monolithic disk_type -> OSError.
            handle_configs[b"child"]["number_of_extents"] = 1
            handle_configs[b"child"]["disk_type"] = pyvmdk.disk_types.MONOLITHIC_FLAT
            with self.assertRaises(OSError):
                vmdk_helper.VMDKOpenHandle(
                    resolver_context, file_system, child_path_spec
                )

            # 4) Missing extent with non-sparse extent type -> OSError.
            handle_configs[b"child"]["disk_type"] = pyvmdk.disk_types.MONOLITHIC_SPARSE
            handle_configs[b"child"]["extent_descriptors"] = [
                types.SimpleNamespace(
                    filename="missing.vmdk", type=pyvmdk.extent_types.FLAT
                )
            ]
            with self.assertRaises(OSError):
                vmdk_helper.VMDKOpenHandle(
                    resolver_context, file_system, child_path_spec
                )

            # 5) _VMDKOpenParentImage errors: max depth, missing location, nested
            #    parent, content_identifier mismatch, recursive parent chain.
            parent_handle = _FakeVMDKHandle()
            parent_handle.parent_filename = "parent.vmdk"
            parent_handle.parent_content_identifier = 0x22222222

            with self.assertRaises(OSError):
                vmdk_helper._VMDKOpenParentImage(
                    resolver_context,
                    file_system,
                    child_path_spec,
                    parent_handle,
                    [],
                    vmdk_helper.MAXIMUM_PARENT_DEPTH + 1,
                )

            with self.assertRaises(errors.PathSpecError):
                vmdk_helper._VMDKOpenParentImage(
                    resolver_context,
                    file_system,
                    test_path_spec,
                    parent_handle,
                    [],
                    1,
                )

            # Content identifier mismatch on parent (with nested_spec parent copy).
            del file_system.FileEntryExistsByPathSpec
            handle_configs[b"parent"] = {
                "extent_descriptors": [
                    types.SimpleNamespace(
                        filename="child-flat.vmdk", type=pyvmdk.extent_types.FLAT
                    )
                ],
                "number_of_extents": 1,
                "disk_type": pyvmdk.disk_types.MONOLITHIC_FLAT,
                "content_identifier": 0x99999999,
            }
            original_exists = file_system.FileEntryExistsByPathSpec
            setattr(
                file_system,
                "FileEntryExistsByPathSpec",
                lambda path_spec: path_spec.location
                in ("/parent.vmdk", "/child-flat.vmdk"),
            )
            try:
                with self.assertRaises(OSError):
                    vmdk_helper.VMDKOpenParentImages(
                        resolver_context, file_system, nested_path_spec, parent_handle
                    )

                # Recursive 2-level parent chain (child -> parent -> grandparent).
                handle_configs[b"parent"]["content_identifier"] = 0x22222222
                handle_configs[b"parent"]["parent_filename"] = "grandparent.vmdk"
                handle_configs[b"parent"]["parent_content_identifier"] = 0x11111111
                handle_configs[b"grandparent"] = {
                    "extent_descriptors": [
                        types.SimpleNamespace(
                            filename="child-flat.vmdk", type=pyvmdk.extent_types.FLAT
                        )
                    ],
                    "number_of_extents": 1,
                    "disk_type": pyvmdk.disk_types.MONOLITHIC_FLAT,
                    "content_identifier": 0x11111111,
                }
                file_system.AddFileEntry("/grandparent.vmdk", file_data=b"grandparent")
                setattr(
                    file_system,
                    "FileEntryExistsByPathSpec",
                    lambda path_spec: path_spec.location
                    in ("/parent.vmdk", "/grandparent.vmdk", "/child-flat.vmdk"),
                )
                parents = vmdk_helper.VMDKOpenParentImages(
                    resolver_context, file_system, child_path_spec, parent_handle
                )
                self.assertEqual(len(parents), 2)

                # Direct cycle (parent -> child) raises OSError.
                handle_configs[b"parent"]["parent_filename"] = "child.vmdk"
                with self.assertRaises(OSError):
                    vmdk_helper.VMDKOpenParentImages(
                        resolver_context, file_system, child_path_spec, parent_handle
                    )
            finally:
                setattr(file_system, "FileEntryExistsByPathSpec", original_exists)
        finally:
            pyvmdk.handle = original_handle
            _FakeVMDKHandle.handle_configs = {}
            resolver.Resolver.OpenFileObject = original_open_file_object


if __name__ == "__main__":
    unittest.main()
