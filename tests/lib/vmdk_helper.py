#!/usr/bin/env python3
"""Tests for the helper functions for VMDK image support."""

import unittest

from dfvfs.lib import vmdk_helper

from tests import test_lib as shared_test_lib


class TestVMDKHandle:
    """VMDK handle for testing.

    Attributes:
      parent_content_identifier (int): content identifier of the parent image.
      parent_filename (str): filename hint of the parent image.
    """

    def __init__(self, parent_filename=None, parent_content_identifier=None):
        """Initializes a VMDK handle for testing.

        Args:
          parent_filename (Optional[str]): filename hint of the parent image.
          parent_content_identifier (Optional[int]): content identifier of
              the parent image.
        """
        super().__init__()
        self.parent_content_identifier = parent_content_identifier
        self.parent_filename = parent_filename


class VMDKHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the helper functions for VMDK image support."""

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


if __name__ == "__main__":
    unittest.main()
