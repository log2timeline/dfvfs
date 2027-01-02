#!/usr/bin/env python3
"""Tests for the source scanner object."""

import tempfile
import types
import unittest

import pytsk3

from dfvfs.analyzer import analyzer
from dfvfs.helpers import source_scanner
from dfvfs.lib import apfs_helper
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import raw_helper
from dfvfs.lib import tsk_partition
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import resolver
from dfvfs.volume import tsk_volume_system

from tests import test_lib as shared_test_lib


class SourceScanNodeTest(shared_test_lib.BaseTestCase):
    """Tests the source scanner node."""

    def testTypeIndicator(self):
        """Test the type_indicator property."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        self.assertEqual(test_node.type_indicator, definitions.TYPE_INDICATOR_FAKE)

    def testGetSubNodeByLocation(self):
        """Test the GetSubNodeByLocation function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        sub_node = test_node.GetSubNodeByLocation("/")
        self.assertIsNone(sub_node)

    def testGetUnscannedSubNode(self):
        """Test the GetUnscannedSubNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        sub_node = test_node.GetUnscannedSubNode()
        self.assertIsNotNone(sub_node)

        child_path_spec = fake_path_spec.FakePathSpec(location="/child")
        child_node = source_scanner.SourceScanNode(child_path_spec)
        test_node.sub_nodes.append(child_node)
        test_node.scanned = True

        self.assertEqual(test_node.GetUnscannedSubNode(), child_node)

        child_node.scanned = True
        self.assertIsNone(test_node.GetUnscannedSubNode())

    def testIsSystemLevel(self):
        """Test the IsSystemLevel function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        self.assertTrue(test_node.IsSystemLevel())

    def testIsVolumeSystem(self):
        """Test the IsVolumeSystem function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        self.assertFalse(test_node.IsVolumeSystem())

    def testSupportsEncryption(self):
        """Test the SupportsEncryption function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_node = source_scanner.SourceScanNode(test_fake_path_spec)

        self.assertFalse(test_node.SupportsEncryption())


class SourceScannerContextTest(shared_test_lib.BaseTestCase):
    """Tests the source scanner context."""

    # pylint: disable=protected-access

    def testLockedScanNodes(self):
        """Test the locked_scan_nodes property."""
        test_context = source_scanner.SourceScannerContext()

        locked_scan_nodes = list(test_context.locked_scan_nodes)
        self.assertEqual(locked_scan_nodes, [])

    def testAddScanNode(self):
        """Test the AddScanNode function."""
        test_context = source_scanner.SourceScannerContext()

        self.assertEqual(len(test_context._scan_nodes), 0)

        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertEqual(len(test_context._scan_nodes), 1)

        with self.assertRaises(KeyError):
            test_context.AddScanNode(test_fake_path_spec, None)

        orphan_parent = source_scanner.SourceScanNode(
            fake_path_spec.FakePathSpec(location="/missing")
        )
        child_path_spec = fake_path_spec.FakePathSpec(location="/child")
        with self.assertRaises(RuntimeError):
            test_context.AddScanNode(child_path_spec, orphan_parent)

    def testGetRootScanNode(self):
        """Test the GetRootScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        root_node = test_context.GetRootScanNode()
        self.assertIsNone(root_node)

        test_context.AddScanNode(test_fake_path_spec, None)

        root_node = test_context.GetRootScanNode()
        self.assertIsNotNone(root_node)

    def testGetScanNode(self):
        """Test the GetScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        scan_node = test_context.GetScanNode(test_fake_path_spec)
        self.assertIsNone(scan_node)

        test_context.AddScanNode(test_fake_path_spec, None)

        scan_node = test_context.GetScanNode(test_fake_path_spec)
        self.assertIsNotNone(scan_node)

    def testGetUnscannedScanNode(self):
        """Test the GetUnscannedScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        scan_node = test_context.GetUnscannedScanNode()
        self.assertIsNone(scan_node)

        root_node = test_context.AddScanNode(test_fake_path_spec, None)

        scan_node = test_context.GetUnscannedScanNode()
        self.assertIsNotNone(scan_node)

        root_node.scanned = True
        self.assertIsNone(test_context.GetUnscannedScanNode())

    def testHasFileSystemScanNodes(self):
        """Test the HasFileSystemScanNodes function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        self.assertFalse(test_context.HasFileSystemScanNodes())

        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertTrue(test_context.HasFileSystemScanNodes())

    def testHasLockedScanNodes(self):
        """Test the HasLockedScanNodes function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        self.assertFalse(test_context.HasLockedScanNodes())

        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertFalse(test_context.HasLockedScanNodes())

        test_context.LockScanNode(test_fake_path_spec)

        self.assertTrue(test_context.HasLockedScanNodes())

    def testHasScanNode(self):
        """Test the HasScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        self.assertFalse(test_context.HasScanNode(test_fake_path_spec))

        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertTrue(test_context.HasScanNode(test_fake_path_spec))

    def testIsLockedScanNode(self):
        """Test the IsLockedScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        self.assertFalse(test_context.IsLockedScanNode(test_fake_path_spec))

        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertFalse(test_context.IsLockedScanNode(test_fake_path_spec))

        test_context.LockScanNode(test_fake_path_spec)

        self.assertTrue(test_context.IsLockedScanNode(test_fake_path_spec))

    def testIsSourceTypeDirectory(self):
        """Test the IsSourceTypeDirectory function."""
        test_context = source_scanner.SourceScannerContext()

        self.assertIsNone(test_context.IsSourceTypeDirectory())

        test_context.source_type = definitions.SOURCE_TYPE_DIRECTORY
        self.assertTrue(test_context.IsSourceTypeDirectory())

        test_context.source_type = definitions.SOURCE_TYPE_FILE
        self.assertFalse(test_context.IsSourceTypeDirectory())

    def testIsSourceTypeFile(self):
        """Test the IsSourceTypeFile function."""
        test_context = source_scanner.SourceScannerContext()

        self.assertIsNone(test_context.IsSourceTypeFile())

        test_context.source_type = definitions.SOURCE_TYPE_FILE
        self.assertTrue(test_context.IsSourceTypeFile())

        test_context.source_type = definitions.SOURCE_TYPE_DIRECTORY
        self.assertFalse(test_context.IsSourceTypeFile())

    def testLockScanNode(self):
        """Test the LockScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        with self.assertRaises(KeyError):
            test_context.LockScanNode(test_fake_path_spec)

        test_context.AddScanNode(test_fake_path_spec, None)

        test_context.LockScanNode(test_fake_path_spec)

    def testOpenSourcePath(self):
        """Test the OpenSourcePath function."""
        test_context = source_scanner.SourceScannerContext()

        self.assertEqual(len(test_context._scan_nodes), 0)

        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        test_context.OpenSourcePath(test_path)

        self.assertEqual(len(test_context._scan_nodes), 1)

    def testRemoveScanNode(self):
        """Test the RemoveScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        parent_node = test_context.RemoveScanNode(test_fake_path_spec)
        self.assertIsNone(parent_node)

        self.assertEqual(len(test_context._scan_nodes), 0)

        test_context.AddScanNode(test_fake_path_spec, None)

        self.assertEqual(len(test_context._scan_nodes), 1)

        root_node = test_context.GetRootScanNode()
        child_path_spec = fake_path_spec.FakePathSpec(location="/child")
        test_context.AddScanNode(child_path_spec, root_node)

        with self.assertRaises(RuntimeError):
            test_context.RemoveScanNode(test_fake_path_spec)

        parent_node = test_context.RemoveScanNode(child_path_spec)
        self.assertEqual(parent_node, root_node)

        parent_node = test_context.RemoveScanNode(test_fake_path_spec)
        self.assertIsNone(parent_node)

        self.assertEqual(len(test_context._scan_nodes), 0)

    def testSetSourceType(self):
        """Test the SetSourceType function."""
        test_context = source_scanner.SourceScannerContext()

        test_context.SetSourceType(definitions.SOURCE_TYPE_FILE)
        self.assertEqual(test_context.source_type, definitions.SOURCE_TYPE_FILE)

        test_context.SetSourceType(definitions.SOURCE_TYPE_DIRECTORY)
        self.assertEqual(test_context.source_type, definitions.SOURCE_TYPE_FILE)

    def testUnlockScanNode(self):
        """Test the UnlockScanNode function."""
        test_fake_path_spec = fake_path_spec.FakePathSpec(location="/")
        test_context = source_scanner.SourceScannerContext()

        with self.assertRaises(KeyError):
            test_context.UnlockScanNode(test_fake_path_spec, "password", "test")

        test_context.AddScanNode(test_fake_path_spec, None)

        with self.assertRaises(KeyError):
            test_context.UnlockScanNode(test_fake_path_spec, "password", "test")

        test_context.LockScanNode(test_fake_path_spec)

        test_context.UnlockScanNode(test_fake_path_spec, "password", "test")


class SourceScannerTest(shared_test_lib.BaseTestCase):
    """The unit test for the source scanner."""

    # pylint: disable=protected-access

    _APFS_PASSWORD = "apfs-TEST"
    _BDE_PASSWORD = "bde-TEST"
    _FVDE_PASSWORD = "fvde-TEST"
    _LUKSDE_PASSWORD = "luksde-TEST"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._source_scanner = source_scanner.SourceScanner()

    def _GetTestScanNode(self, scan_context):
        """Retrieves the scan node for testing.

        Retrieves the first scan node, from the root upwards, with more or less
        than 1 sub node.

        Args:
          scan_context (ScanContext): scan context.

        Returns:
          SourceScanNode: scan node.
        """
        scan_node = scan_context.GetRootScanNode()
        while len(scan_node.sub_nodes) == 1:
            scan_node = scan_node.sub_nodes[0]

        return scan_node

    # TODO: add tests for _ScanEncryptedVolumeNode.
    # TODO: add tests for _ScanNode.
    # TODO: add tests for _ScanVolumeSystemRootNode.

    def testGetVolumeIdentifiers(self):
        """Test the GetVolumeIdentifiers function."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_tsk_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION, parent=test_raw_path_spec
        )
        volume_system = tsk_volume_system.TSKVolumeSystem()
        volume_system.Open(test_tsk_partition_path_spec)

        volume_identifiers = self._source_scanner.GetVolumeIdentifiers(volume_system)
        self.assertEqual(volume_identifiers, ["p1", "p5"])

    def testScanOnAPFS(self):
        """Test the Scan function on an APFS image."""
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = scan_context.GetRootScanNode()
        self.assertIsNotNone(scan_node)

        scan_node = scan_node.sub_nodes[0].sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS_CONTAINER
        )
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS_CONTAINER
        )
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS)

    def testScanOnAPM(self):
        """Test the Scan function on APM."""
        test_path = self._GetTestFilePath(["apm.dmg"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = scan_context.GetRootScanNode()
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_OS)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_RAW)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_APM_BACK_END)

        if scan_node.type_indicator == definitions.TYPE_INDICATOR_TSK_PARTITION:
            self.assertEqual(len(scan_node.sub_nodes), 5)
            scan_node = scan_node.sub_nodes[3]
        else:
            self.assertEqual(len(scan_node.sub_nodes), 1)
            scan_node = scan_node.sub_nodes[0]

        scan_node = scan_node.GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_HFS_BACK_END)

    def testScanOnEncryptedAPFS(self):
        """Test the Scan function on an encrypted APFS image."""
        resolver.Resolver.key_chain.Empty()

        test_path = self._GetTestFilePath(["apfs_encrypted.dmg"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = scan_context.GetRootScanNode()
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_OS)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_RAW)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)

        if scan_node.type_indicator == definitions.TYPE_INDICATOR_GPT:
            self.assertEqual(len(scan_node.sub_nodes), 1)
            scan_node = scan_node.sub_nodes[0]
        else:
            # The pytsk partition back-end yields more than 1 scan node for various
            # metadata and unallocated parts of the GPT.
            self.assertEqual(len(scan_node.sub_nodes), 6)
            scan_node = scan_node.sub_nodes[4]

        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS_CONTAINER
        )
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS_CONTAINER
        )
        self.assertEqual(len(scan_node.sub_nodes), 0)

        self.assertTrue(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Unlock(
            scan_context, scan_node.path_spec, "password", self._APFS_PASSWORD
        )
        self.assertFalse(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Scan(scan_context, scan_path_spec=scan_node.path_spec)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_APFS)

    def testScanOnGPT(self):
        """Test the Scan function on GPT."""
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)

        self.assertEqual(len(scan_node.sub_nodes), 2)

        scan_node = scan_node.sub_nodes[0].GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

        # BackEndError while scanning one partition does not abort sibling
        # partitions in the same volume system.
        partial_scanner = source_scanner.SourceScanner()
        original_scan_node = partial_scanner._ScanNode

        def _FailFirstPartition(context_obj, node, auto_recurse=True, depth=0):
            """Raises BackEndError for /p1 while letting /p2 succeed."""
            if getattr(node.path_spec, "location", None) == "/p1":
                raise errors.BackEndError("corrupt partition 1")
            return original_scan_node(
                context_obj, node, auto_recurse=auto_recurse, depth=depth
            )

        setattr(partial_scanner, "_ScanNode", _FailFirstPartition)
        partial_context = source_scanner.SourceScannerContext()
        partial_context.OpenSourcePath(test_path)
        partial_scanner.Scan(partial_context)
        partial_gpt = self._GetTestScanNode(partial_context)
        self.assertEqual(len(partial_gpt.sub_nodes), 2)
        self.assertTrue(partial_gpt.sub_nodes[0].scanned)
        self.assertIsNotNone(partial_gpt.sub_nodes[1].GetSubNodeByLocation("/"))

    def testScanOnEmptyGPT(self):
        """Test the Scan function on an empty GPT without MBR partitions."""
        test_path = self._GetTestFilePath(["gpt_empty.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        self.assertFalse(scan_context.HasFileSystemScanNodes())

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)

        self.assertEqual(len(scan_node.sub_nodes), 2)

        self.assertIsNotNone(scan_node.sub_nodes[0])
        self.assertEqual(
            scan_node.sub_nodes[0].type_indicator, definitions.PREFERRED_GPT_BACK_END
        )
        self.assertEqual(len(scan_node.sub_nodes[0].sub_nodes), 0)

        self.assertIsNotNone(scan_node.sub_nodes[1])
        self.assertEqual(
            scan_node.sub_nodes[1].type_indicator,
            definitions.TYPE_INDICATOR_TSK_PARTITION,
        )

        # Empty-GPT MBR fallback propagates configured sector_size.
        custom_scanner = source_scanner.SourceScanner(sector_size=4096)
        custom_context = source_scanner.SourceScannerContext()
        custom_context.OpenSourcePath(test_path)
        custom_scanner.Scan(custom_context)
        custom_node = self._GetTestScanNode(custom_context)
        self.assertEqual(len(custom_node.sub_nodes), 2)
        self.assertEqual(custom_node.sub_nodes[1].path_spec.sector_size, 4096)

    def testScanOnEmptyGPTWithMBR(self):
        """Test the Scan function on an empty GPT with a MBR."""
        test_path = self._GetTestFilePath(["gpt_empty_with_mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)

        self.assertEqual(len(scan_node.sub_nodes), 2)

        self.assertIsNotNone(scan_node.sub_nodes[0])
        self.assertEqual(
            scan_node.sub_nodes[0].type_indicator, definitions.PREFERRED_GPT_BACK_END
        )
        scan_node = scan_node.sub_nodes[1]

        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )
        scan_node = scan_node.sub_nodes[2].GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

    def testScanOnEmptyGPTInMBR(self):
        """Test the Scan function on an empty GPT stored in a MBR partition."""
        test_path = self._GetTestFilePath(["gpt_empty_in_mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        self.assertFalse(scan_context.HasFileSystemScanNodes())
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

        # The MBR partition contains an empty GPT which is scanned for volume
        # systems, but does not result in a GPT volume system, since it does
        # not contain any partitions.
        scan_node = scan_node.sub_nodes[2]
        self.assertIsNotNone(scan_node)
        self.assertEqual(len(scan_node.sub_nodes), 0)

    def testScanOnGPTInMBR(self):
        """Test the Scan function on a GPT stored in a MBR partition."""
        test_path = self._GetTestFilePath(["gpt_in_mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        self.assertFalse(scan_context.HasFileSystemScanNodes())
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

        # The MBR partition contains a GPT with one partition which is scanned
        # as a nested GPT volume system.
        scan_node = scan_node.sub_nodes[2]
        self.assertIsNotNone(scan_node)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(len(scan_node.sub_nodes), 0)

    def testScanOnLVM(self):
        """Test the Scan function on LVM."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_LVM)

        self.assertEqual(len(scan_node.sub_nodes), 2)

        scan_node = scan_node.sub_nodes[0].GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

    def testScanOnLUKSDE(self):
        """Test the Scan function on LUKSDE."""
        test_path = self._GetTestFilePath(["luks1.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_LUKSDE)

        self.assertEqual(len(scan_node.sub_nodes), 0)

        self._source_scanner.Unlock(
            scan_context, scan_node.path_spec, "password", self._LUKSDE_PASSWORD
        )
        self.assertFalse(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Scan(scan_context, scan_path_spec=scan_node.path_spec)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

    def testScanOnMBR(self):
        """Test the Scan function on MBR."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )
        self.assertEqual(len(scan_node.sub_nodes), 8)

        scan_node = scan_node.sub_nodes[6].GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

        # Iterative scanning with auto_recurse=False terminates without looping
        # on unallocated offset-0 MBR pseudo-parts.
        iter_context = source_scanner.SourceScannerContext()
        iter_context.OpenSourcePath(test_path)
        iterations = 0
        while iter_context.GetUnscannedScanNode() is not None:
            self._source_scanner.Scan(iter_context, auto_recurse=False)
            iterations += 1
            self.assertLess(iterations, 50)
        self.assertIsNone(iter_context.GetUnscannedScanNode())

    def testScanOnUFS1InMBR(self):
        """Test the Scan function on a UFS1 volume stored in a MBR partition."""
        test_path = self._GetTestFilePath(["ufs1_in_mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

        # The MBR partition contains a UFS1 volume with a BSD disklabel which
        # is scanned as a nested TSK partition table.
        scan_node = scan_node.sub_nodes[2]
        self.assertIsNotNone(scan_node)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

        scan_node = scan_node.GetSubNodeByLocation("/p1")
        self.assertIsNotNone(scan_node)
        self.assertEqual(len(scan_node.sub_nodes), 0)

    def testScanOnVSS(self):
        """Test the Scan function on VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_RAW)
        self.assertEqual(len(scan_node.sub_nodes), 2)

        scan_node = scan_node.sub_nodes[0]

        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_VSHADOW)
        self.assertEqual(len(scan_node.sub_nodes), 2)

        scan_node = scan_node.sub_nodes[0]
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_VSHADOW)
        # By default the file system inside a VSS volume is not scanned.
        self.assertEqual(len(scan_node.sub_nodes), 0)

        self._source_scanner.Scan(scan_context, scan_path_spec=scan_node.path_spec)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        if definitions.PREFERRED_NTFS_BACK_END == definitions.TYPE_INDICATOR_NTFS:
            sub_node_location = "\\"
        else:
            sub_node_location = "/"

        scan_node = scan_node.GetSubNodeByLocation(sub_node_location)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_NTFS_BACK_END)

    def testScanOnBDE(self):
        """Test the Scan function on BDE."""
        resolver.Resolver.key_chain.Empty()

        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_RAW)

        scan_node = scan_node.GetSubNodeByLocation(None)
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_BDE)
        self.assertEqual(len(scan_node.sub_nodes), 0)

        self.assertTrue(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Unlock(
            scan_context, scan_node.path_spec, "password", self._BDE_PASSWORD
        )
        self.assertFalse(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Scan(scan_context, scan_path_spec=scan_node.path_spec)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        if definitions.PREFERRED_FAT_BACK_END == definitions.TYPE_INDICATOR_FAT:
            sub_node_location = "\\"
        else:
            sub_node_location = "/"

        scan_node = scan_node.GetSubNodeByLocation(sub_node_location)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_FAT_BACK_END)

    def testScanOnFVDE(self):
        """Test the Scan function on FVDE."""
        resolver.Resolver.key_chain.Empty()

        test_path = self._GetTestFilePath(["fvdetest.qcow2"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = scan_context.GetRootScanNode()
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_OS)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_QCOW)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)

        if scan_node.type_indicator == definitions.TYPE_INDICATOR_GPT:
            self.assertEqual(len(scan_node.sub_nodes), 1)
            scan_node = scan_node.sub_nodes[0]
        else:
            # The pytsk partition back-end yields more than 1 scan node for various
            # metadata and unallocated parts of the GPT.
            self.assertEqual(len(scan_node.sub_nodes), 6)
            scan_node = scan_node.sub_nodes[4]

        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_GPT_BACK_END)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_CS)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_CS)
        self.assertEqual(len(scan_node.sub_nodes), 0)

        self.assertTrue(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Unlock(
            scan_context, scan_node.path_spec, "password", self._FVDE_PASSWORD
        )
        self.assertFalse(scan_context.IsLockedScanNode(scan_node.path_spec))

        self._source_scanner.Scan(scan_context, scan_path_spec=scan_node.path_spec)
        self.assertEqual(len(scan_node.sub_nodes), 1)

        scan_node = scan_node.sub_nodes[0]
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_HFS_BACK_END)

    def testScanOnDirectory(self):
        """Test the Scan function on a directory."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(scan_context.source_type, definitions.SOURCE_TYPE_DIRECTORY)

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_OS)

    def testScanOnFile(self):
        """Test the Scan function on a file."""
        test_path = self._GetTestFilePath(["testdir_os", "file1.txt"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(scan_context.source_type, definitions.SOURCE_TYPE_FILE)

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.TYPE_INDICATOR_OS)

    def testScanOnRAW(self):
        """Test the Scan function on a RAW image."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )
        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

        self.assertEqual(len(scan_node.sub_nodes), 0)

    def testScanOnGzipCompressedRAW(self):
        """Test the Scan function on a gzip compressed RAW image."""
        test_path = self._GetTestFilePath(["ext2.raw.gz"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertIsNotNone(scan_node.path_spec)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

        self.assertEqual(len(scan_node.sub_nodes), 0)

        test_path = self._GetTestFilePath(["mbr.raw.gz"])
        self._SkipIfPathNotExists(test_path)

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        self._source_scanner.Scan(scan_context)
        self.assertEqual(
            scan_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)
        self.assertEqual(
            scan_node.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

        self.assertEqual(len(scan_node.sub_nodes), 8)

        scan_node = scan_node.sub_nodes[6].GetSubNodeByLocation("/")
        self.assertIsNotNone(scan_node)
        self.assertEqual(scan_node.type_indicator, definitions.PREFERRED_EXT_BACK_END)

    def testScanOnNonExisting(self):
        """Test the Scan function on non-existing image file."""
        test_path = self._GetTestFilePath(["nosuchfile.raw"])
        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        with self.assertRaises(errors.BackEndError):
            self._source_scanner.Scan(scan_context)

    def testScanForFileSystemOnVSS(self):
        """Test the ScanForFileSystem function on VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_vss_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, store_index=1, parent=test_raw_path_spec
        )
        path_spec = self._source_scanner.ScanForFileSystem(test_vss_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.PREFERRED_NTFS_BACK_END)

    def testScanForFileSystemOnBodyFile(self):
        """Test the ScanForFileSystem function on a body file."""
        test_path = self._GetTestFilePath(["mactime.body"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForFileSystem(test_os_path_spec)
        self.assertIsNone(path_spec)

    def testScanForStorageMediaImageOnRAW(self):
        """Test the ScanForStorageMediaImage function on a RAW image."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_RAW)

    def testScanForStorageMediaImageOnSplitRAW(self):
        """Test the ScanForStorageMediaImage function on a split RAW image."""
        test_path = self._GetTestFilePath(["ext2.splitraw.000"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_RAW)

    def testScanForStorageMediaImageOnEWF(self):
        """Test the ScanForStorageMediaImage function on an EWF image."""
        test_path = self._GetTestFilePath(["ext2.E01"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_EWF)

    def testScanForStorageMediaImageOnQCOW(self):
        """Test the ScanForStorageMediaImage function on a QCOW image."""
        test_path = self._GetTestFilePath(["ext2.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_QCOW)

    def testScanForStorageMediaImageOnVHDI(self):
        """Test the ScanForStorageMediaImage function on a VHD image."""
        test_path = self._GetTestFilePath(["ext2.vhd"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_VHDI)

        test_path = self._GetTestFilePath(["ext2.vhdx"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_VHDI)

    def testScanForStorageMediaImageOnVMDK(self):
        """Test the ScanForStorageMediaImage function on a VMDK image."""
        test_path = self._GetTestFilePath(["ext2.vmdk"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_VMDK)

    def testScanForStorageMediaImageOnBodyFile(self):
        """Test the ScanForStorageMediaImage function on a body file."""
        test_path = self._GetTestFilePath(["mactime.body"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForStorageMediaImage(test_os_path_spec)
        self.assertIsNone(path_spec)

    def testScanForVolumeSystemOnPartitionedImage(self):
        """Test the ScanForVolumeSystem function on a partitioned image."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForVolumeSystem(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(
            path_spec.type_indicator, definitions.TYPE_INDICATOR_TSK_PARTITION
        )

    def testScanForVolumeSystemOnVSS(self):
        """Test the ScanForVolumeSystem function on VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        path_spec = self._source_scanner.ScanForVolumeSystem(test_raw_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_VSHADOW)

    def testScanForVolumeSystemOnBDE(self):
        """Test the ScanForVolumeSystem function on BDE."""
        resolver.Resolver.key_chain.Empty()

        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForVolumeSystem(test_os_path_spec)
        self.assertIsNotNone(path_spec)
        self.assertEqual(path_spec.type_indicator, definitions.TYPE_INDICATOR_BDE)

    def testScanForVolumeSystemOnBodyFile(self):
        """Test the ScanForVolumeSystem function on a body file."""
        test_path = self._GetTestFilePath(["mactime.body"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        path_spec = self._source_scanner.ScanForVolumeSystem(test_os_path_spec)
        self.assertIsNone(path_spec)

    def testScanEdgeCasesAndErrors(self):
        """Tests error handling and edge cases in SourceScanner."""
        scan_context = source_scanner.SourceScannerContext()
        root_path_spec = fake_path_spec.FakePathSpec(location="/")
        root_node = scan_context.AddScanNode(root_path_spec, None)

        with self.assertRaises(ValueError):
            self._source_scanner.Scan(None)

        with self.assertRaises(ValueError):
            self._source_scanner._ScanNode(None, root_node)

        with self.assertRaises(ValueError):
            self._source_scanner._ScanNode(scan_context, None)

        # Unlock error conditions.
        missing_path_spec = fake_path_spec.FakePathSpec(location="/missing")
        with self.assertRaises(KeyError):
            self._source_scanner.Unlock(
                scan_context, missing_path_spec, "password", "x"
            )

        with self.assertRaises(KeyError):
            self._source_scanner.Unlock(scan_context, root_path_spec, "password", "x")

        # Scan non-auto-recurse on a RAW image and on a file matching RAW glob.
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)
        non_recurse_context = source_scanner.SourceScannerContext()
        non_recurse_context.OpenSourcePath(test_path)
        self._source_scanner.Scan(non_recurse_context, auto_recurse=False)
        self.assertEqual(
            non_recurse_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
        )

        # File named like a RAW image but containing no file system.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            dummy_raw = f"{temp_directory:s}/not_an_image.raw"
            with open(dummy_raw, "wb") as file_object:
                file_object.write(b"plain text data")

            dummy_context = source_scanner.SourceScannerContext()
            dummy_context.OpenSourcePath(dummy_raw)
            self._source_scanner.Scan(dummy_context)
            self.assertEqual(dummy_context.source_type, definitions.SOURCE_TYPE_FILE)

        # Scanning a file system scan node directly breaks out of volume loop.
        file_system_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_EXT,
            location="/",
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW,
                parent=path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=test_path
                ),
            ),
        )
        file_system_context = source_scanner.SourceScannerContext()
        file_system_node = file_system_context.AddScanNode(file_system_path_spec, None)
        self._source_scanner._ScanNode(file_system_context, file_system_node)
        self.assertTrue(file_system_node.scanned)

        # ScanForVolumeSystem on volume system root returns itself.
        volume_system_root_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT,
            location="/",
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=test_path
            ),
        )
        self.assertEqual(
            self._source_scanner.ScanForVolumeSystem(volume_system_root_path_spec),
            volume_system_root_path_spec,
        )

        # _ScanNode on a volume system root with auto_recurse=False and
        # _ScanNode where ScanForVolumeSystem returns a non-root node.
        vss_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(vss_path)
        vss_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=vss_path
        )
        vss_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=vss_os_path_spec
        )
        vss_store_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, store_index=0, parent=vss_raw_path_spec
        )

        # Device source_type branches and error handling via stubbed helpers.
        fake_device_entry = types.SimpleNamespace(
            IsDirectory=lambda: False,
            IsDevice=lambda: True,
        )
        original_open_file_entry = resolver.Resolver.OpenFileEntry
        original_scan_image = self._source_scanner.ScanForStorageMediaImage
        original_scan_volume_system = self._source_scanner.ScanForVolumeSystem
        original_scan_file_system = self._source_scanner.ScanForFileSystem
        try:
            # 1) Storage media image on device.
            resolver.Resolver.OpenFileEntry = classmethod(
                lambda _cls, _path_spec, resolver_context=None: fake_device_entry
            )
            device_context = source_scanner.SourceScannerContext()
            device_context.OpenSourcePath(test_path)
            self._source_scanner.Scan(device_context, auto_recurse=False)
            self.assertEqual(
                device_context.source_type, definitions.SOURCE_TYPE_STORAGE_MEDIA_DEVICE
            )

            # 2) Volume system on device without storage media image wrapper.
            setattr(
                self._source_scanner,
                "ScanForStorageMediaImage",
                lambda _path_spec: None,
            )
            setattr(
                self._source_scanner,
                "ScanForVolumeSystem",
                lambda _path_spec: vss_store_path_spec,
            )
            device_volume_system_context = source_scanner.SourceScannerContext()
            device_volume_system_context.OpenSourcePath(test_path)
            self._source_scanner.Scan(device_volume_system_context, auto_recurse=False)
            self.assertEqual(
                device_volume_system_context.source_type,
                definitions.SOURCE_TYPE_STORAGE_MEDIA_DEVICE,
            )

            # 3) VSS non-root node returned during auto_recurse=True skips FS scan.
            setattr(
                self._source_scanner,
                "ScanForVolumeSystem",
                lambda path_spec: (
                    vss_store_path_spec if path_spec != vss_store_path_spec else None
                ),
            )
            vss_skip_context = source_scanner.SourceScannerContext()
            vss_skip_context.OpenSourcePath(test_path)
            self._source_scanner.Scan(vss_skip_context, auto_recurse=True)

            # 4) Volume system returns already-known root node -> hits
            #    not scan_context.updated break and IsVolumeSystemRoot pass.
            known_volume_system_context = source_scanner.SourceScannerContext()
            known_volume_system_node = known_volume_system_context.AddScanNode(
                volume_system_root_path_spec, None
            )
            known_volume_system_context.updated = False
            setattr(
                self._source_scanner,
                "ScanForVolumeSystem",
                lambda _path_spec: volume_system_root_path_spec,
            )
            is_volume_system_root_calls = iter([False, True])
            setattr(
                known_volume_system_node,
                "IsVolumeSystemRoot",
                lambda: next(is_volume_system_root_calls),
            )
            self._source_scanner._ScanNode(
                known_volume_system_context, known_volume_system_node
            )

            # 5) File system directly on device.
            setattr(
                self._source_scanner, "ScanForVolumeSystem", lambda _path_spec: None
            )
            setattr(
                self._source_scanner,
                "ScanForFileSystem",
                lambda _path_spec: file_system_path_spec,
            )
            device_file_system_context = source_scanner.SourceScannerContext()
            device_file_system_context.OpenSourcePath(test_path)
            self._source_scanner.Scan(device_file_system_context)
            self.assertEqual(
                device_file_system_context.source_type,
                definitions.SOURCE_TYPE_STORAGE_MEDIA_DEVICE,
            )

            # 6) _ScanEncryptedVolumeNode when OpenFileEntry returns None.
            resolver.Resolver.OpenFileEntry = classmethod(
                lambda _cls, _path_spec, resolver_context=None: None
            )
            self.assertFalse(
                self._source_scanner._ScanEncryptedVolumeNode(device_context, root_node)
            )

            # 7) _ScanVolumeSystemRootNode catches BackEndError from OpenFileEntry.
            def _RaiseBackEndError(_cls, _path_spec, resolver_context=None):
                """Raises BackEndError."""
                raise errors.BackEndError("boom")

            resolver.Resolver.OpenFileEntry = classmethod(_RaiseBackEndError)
            self._source_scanner._ScanVolumeSystemRootNode(
                known_volume_system_context, known_volume_system_node
            )

            # 8) _PartitionTableHasPartitions error and non-directory branches.
            self.assertFalse(
                self._source_scanner._PartitionTableHasPartitions(
                    definitions.TYPE_INDICATOR_GPT, vss_raw_path_spec
                )
            )
            resolver.Resolver.OpenFileEntry = classmethod(
                lambda _cls, _path_spec, resolver_context=None: fake_device_entry
            )
            self.assertFalse(
                self._source_scanner._PartitionTableHasPartitions(
                    definitions.TYPE_INDICATOR_GPT, vss_raw_path_spec
                )
            )
        finally:
            resolver.Resolver.OpenFileEntry = original_open_file_entry
            setattr(
                self._source_scanner, "ScanForStorageMediaImage", original_scan_image
            )
            setattr(
                self._source_scanner, "ScanForVolumeSystem", original_scan_volume_system
            )
            setattr(
                self._source_scanner, "ScanForFileSystem", original_scan_file_system
            )

        # Analyzer error / multi-indicator branches.
        def _RaiseRuntimeError(_cls, _path_spec, resolver_context=None):
            """Raises RuntimeError."""
            raise RuntimeError("analyzer failure")

        original_get_file_system = analyzer.Analyzer.GetFileSystemTypeIndicators
        original_get_image = analyzer.Analyzer.GetStorageMediaImageTypeIndicators
        original_get_volume_system = analyzer.Analyzer.GetVolumeSystemTypeIndicators
        original_raw_glob = raw_helper.RawGlobPathSpec
        original_open_file_system = resolver.Resolver.OpenFileSystem
        original_has_scannable = tsk_partition.TSKVolumeInfoHasScannablePartitions
        original_volume_info = pytsk3.Volume_Info
        original_apfs_unlock = apfs_helper.APFSUnlockVolume
        try:
            # ScanForFileSystem RuntimeError and OSError -> BackEndError.
            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                _RaiseRuntimeError
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForFileSystem(vss_os_path_spec)

            def _RaiseAnalyzerOSError(_cls, _path_spec, resolver_context=None):
                """Raises OSError."""
                raise OSError("read error")

            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                _RaiseAnalyzerOSError
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForFileSystem(vss_os_path_spec)

            # Multiple FS indicators: HFS, NTFS, and unrecognized combo.
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: None
            )
            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.PREFERRED_HFS_BACK_END,
                    definitions.TYPE_INDICATOR_TSK,
                ]
            )
            hfs_path_spec = self._source_scanner.ScanForFileSystem(vss_os_path_spec)
            self.assertEqual(
                hfs_path_spec.type_indicator, definitions.PREFERRED_HFS_BACK_END
            )

            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.PREFERRED_NTFS_BACK_END,
                    definitions.TYPE_INDICATOR_TSK,
                ]
            )
            ntfs_path_spec = self._source_scanner.ScanForFileSystem(vss_os_path_spec)
            self.assertEqual(
                ntfs_path_spec.type_indicator, definitions.PREFERRED_NTFS_BACK_END
            )

            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.TYPE_INDICATOR_FAT,
                    definitions.TYPE_INDICATOR_XFS,
                ]
            )
            xfs_path_spec = self._source_scanner.ScanForFileSystem(vss_os_path_spec)
            self.assertEqual(
                xfs_path_spec.type_indicator, definitions.TYPE_INDICATOR_XFS
            )

            # Reformatted partition with stale EXT signature falls back to FAT.
            # pylint: disable=unused-argument
            def _OpenOnlyFAT(_cls, path_spec, resolver_context=None):
                """Succeeds only for FAT file systems."""
                if path_spec.type_indicator != definitions.TYPE_INDICATOR_FAT:
                    raise errors.BackEndError("Stale signature.")
                return object()

            resolver.Resolver.OpenFileSystem = classmethod(_OpenOnlyFAT)
            analyzer.Analyzer.GetFileSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.PREFERRED_EXT_BACK_END,
                    definitions.TYPE_INDICATOR_FAT,
                ]
            )
            fallback_path_spec = self._source_scanner.ScanForFileSystem(
                vss_os_path_spec
            )
            self.assertEqual(
                fallback_path_spec.type_indicator, definitions.TYPE_INDICATOR_FAT
            )
            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: None
            )

            # ScanForStorageMediaImage RuntimeError, OSError, multi-indicator,
            # RawGlob error.
            analyzer.Analyzer.GetStorageMediaImageTypeIndicators = classmethod(
                _RaiseRuntimeError
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForStorageMediaImage(vss_os_path_spec)

            analyzer.Analyzer.GetStorageMediaImageTypeIndicators = classmethod(
                _RaiseAnalyzerOSError
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForStorageMediaImage(vss_os_path_spec)

            analyzer.Analyzer.GetStorageMediaImageTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.TYPE_INDICATOR_EWF,
                    definitions.TYPE_INDICATOR_QCOW,
                ]
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForStorageMediaImage(vss_os_path_spec)

            analyzer.Analyzer.GetStorageMediaImageTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: []
            )

            def _RaisePathSpecError(_file_system, _path_spec):
                """Raises PathSpecError."""
                raise errors.PathSpecError("bad glob")

            raw_helper.RawGlobPathSpec = _RaisePathSpecError
            self.assertIsNone(
                self._source_scanner.ScanForStorageMediaImage(vss_os_path_spec)
            )

            # ScanForVolumeSystem RuntimeError, multi-indicator, nested TSK check.
            analyzer.Analyzer.GetVolumeSystemTypeIndicators = classmethod(
                _RaiseRuntimeError
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForVolumeSystem(vss_os_path_spec)

            # Multi-indicator volume system where only one candidate opens
            # cleanly returns the valid candidate instead of aborting.
            # pylint: disable=unused-argument
            def _OpenOnlyGPT(_cls, path_spec, resolver_context=None):
                """Succeeds only for GPT volume systems."""
                if path_spec.type_indicator != definitions.TYPE_INDICATOR_GPT:
                    raise errors.BackEndError("False positive volume signature.")
                return object()

            resolver.Resolver.OpenFileSystem = classmethod(_OpenOnlyGPT)
            analyzer.Analyzer.GetVolumeSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.TYPE_INDICATOR_CS,
                    definitions.TYPE_INDICATOR_GPT,
                ]
            )
            resolved_vs_spec = self._source_scanner.ScanForVolumeSystem(
                vss_os_path_spec
            )
            self.assertIsNotNone(resolved_vs_spec)
            self.assertEqual(
                resolved_vs_spec.type_indicator, definitions.TYPE_INDICATOR_GPT
            )

            # Single false-positive CS signature falls through to MBR scan.
            analyzer.Analyzer.GetVolumeSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.TYPE_INDICATOR_CS
                ]
            )
            mbr_test_path = self._GetTestFilePath(["mbr.raw"])
            if mbr_test_path:
                mbr_os_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=mbr_test_path
                )
                fallback_mbr_spec = self._source_scanner.ScanForVolumeSystem(
                    mbr_os_spec
                )
                self.assertIsNotNone(fallback_mbr_spec)
                self.assertEqual(
                    fallback_mbr_spec.type_indicator,
                    definitions.TYPE_INDICATOR_TSK_PARTITION,
                )

            resolver.Resolver.OpenFileSystem = classmethod(
                lambda _cls, _path_spec, resolver_context=None: None
            )

            analyzer.Analyzer.GetVolumeSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: [
                    definitions.TYPE_INDICATOR_GPT,
                    definitions.TYPE_INDICATOR_APM,
                ]
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.ScanForVolumeSystem(vss_os_path_spec)

            analyzer.Analyzer.GetVolumeSystemTypeIndicators = classmethod(
                lambda _cls, _path_spec, resolver_context=None: []
            )
            pytsk3.Volume_Info = lambda _image: object()
            tsk_partition.TSKVolumeInfoHasScannablePartitions = (
                lambda _volume_info: False
            )
            nested_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_GPT,
                location="/p1",
                parent=vss_os_path_spec,
            )
            original_open_file_object = resolver.Resolver.OpenFileObject
            resolver.Resolver.OpenFileObject = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    get_size=lambda: 512
                )
            )
            try:
                self.assertIsNone(
                    self._source_scanner.ScanForVolumeSystem(nested_partition_path_spec)
                )
            finally:
                resolver.Resolver.OpenFileObject = original_open_file_object

            # Unlock APFS OSError -> BackEndError.
            apfs_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_APFS_CONTAINER,
                location="/apfs1",
                parent=vss_raw_path_spec,
            )
            apfs_context = source_scanner.SourceScannerContext()
            apfs_context.AddScanNode(apfs_path_spec, None)
            apfs_context.LockScanNode(apfs_path_spec)

            def _RaiseOSError(*_args, **_kwargs):
                """Raises OSError."""
                raise OSError("unlock failed")

            apfs_helper.APFSUnlockVolume = _RaiseOSError
            resolver.Resolver.OpenFileEntry = classmethod(
                lambda _cls, _path_spec, resolver_context=None: types.SimpleNamespace(
                    GetAPFSVolume=object
                )
            )
            with self.assertRaises(errors.BackEndError):
                self._source_scanner.Unlock(
                    apfs_context, apfs_path_spec, "password", "bad"
                )

            # Unlock keeps CoreStorage encrypted_root_plist when volume is still
            # locked waiting for password.
            cs_path_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_CS,
                location="/cs1",
                parent=vss_raw_path_spec,
            )
            cs_context = source_scanner.SourceScannerContext()
            cs_context.AddScanNode(cs_path_spec, None)
            cs_context.LockScanNode(cs_path_spec)
            original_open_file_object = resolver.Resolver.OpenFileObject

            # pylint: disable=unused-argument
            def _FakeOpenCS(_cls, path_spec, resolver_context=None):
                """Simulates real CSFile raising BackEndError while locked."""
                has_plist = (
                    resolver.Resolver.key_chain.GetCredential(
                        path_spec, "encrypted_root_plist"
                    )
                    is not None
                )
                has_password = (
                    resolver.Resolver.key_chain.GetCredential(path_spec, "password")
                    is not None
                )
                if not (has_plist and has_password):
                    raise errors.BackEndError("Unable to unlock volume.")
                return types.SimpleNamespace(is_locked=False)

            resolver.Resolver.OpenFileObject = classmethod(_FakeOpenCS)
            try:
                # Invalid encrypted_root_plist fails OpenFileSystem and rolls back.
                def _RaiseBadPlist(_cls, _path_spec, resolver_context=None):
                    """Simulates invalid encrypted_root_plist failing OpenFileSystem."""
                    raise errors.BackEndError("Invalid encrypted_root_plist.")

                resolver.Resolver.OpenFileSystem = classmethod(_RaiseBadPlist)
                with self.assertRaises(errors.BackEndError):
                    self._source_scanner.Unlock(
                        cs_context,
                        cs_path_spec,
                        "encrypted_root_plist",
                        "/bad.plist",
                    )
                self.assertIsNone(
                    resolver.Resolver.key_chain.GetCredential(
                        cs_path_spec, "encrypted_root_plist"
                    )
                )

                # Valid encrypted_root_plist passes OpenFileSystem and is retained
                # while waiting for password.
                resolver.Resolver.OpenFileSystem = classmethod(
                    lambda _cls, _path_spec, resolver_context=None: object()
                )
                self.assertFalse(
                    self._source_scanner.Unlock(
                        cs_context,
                        cs_path_spec,
                        "encrypted_root_plist",
                        "/EncryptedRoot.plist.wipekey",
                    )
                )
                self.assertEqual(
                    resolver.Resolver.key_chain.GetCredential(
                        cs_path_spec, "encrypted_root_plist"
                    ),
                    "/EncryptedRoot.plist.wipekey",
                )
                self.assertTrue(
                    self._source_scanner.Unlock(
                        cs_context, cs_path_spec, "password", "secret"
                    )
                )
            finally:
                resolver.Resolver.OpenFileObject = original_open_file_object
                resolver.Resolver.key_chain.Empty()

            # Incremental rescan of non-root node whose volume system child
            # already exists terminates instead of looping infinitely.
            rescan_context = source_scanner.SourceScannerContext()
            rescan_root = rescan_context.AddScanNode(vss_os_path_spec, None)
            rescan_raw = rescan_context.AddScanNode(vss_raw_path_spec, rescan_root)
            existing_gpt = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_GPT, parent=vss_raw_path_spec
            )
            rescan_context.AddScanNode(existing_gpt, rescan_raw)
            rescan_context.updated = True

            volume_system_calls = []

            class _RescanSourceScanner(source_scanner.SourceScanner):
                """Source scanner returning an already-present volume system."""

                def ScanForStorageMediaImage(self, _source_path_spec):
                    """Returns None to skip image detection."""
                    return None

                def ScanForVolumeSystem(self, _source_path_spec):
                    """Returns the already-present GPT path spec once."""
                    volume_system_calls.append(1)
                    return existing_gpt

                def ScanForFileSystem(self, _source_path_spec):
                    """Returns None to skip file system detection."""
                    return None

            rescan_scanner = _RescanSourceScanner()
            rescan_scanner._ScanNode(rescan_context, rescan_raw, auto_recurse=False)
            self.assertTrue(rescan_raw.scanned)
            self.assertEqual(len(volume_system_calls), 1)

            # Corrupt BDE node does not abort _ScanNode for sibling partitions.
            def _RaiseCorruptBDE(_cls, _path_spec, resolver_context=None):
                """Simulates a corrupt BDE header raising BackEndError."""
                raise errors.BackEndError("Corrupt BDE volume.")

            resolver.Resolver.OpenFileEntry = classmethod(_RaiseCorruptBDE)
            corrupt_bde_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_BDE, parent=vss_raw_path_spec
            )
            bde_context = source_scanner.SourceScannerContext()
            bde_node = bde_context.AddScanNode(corrupt_bde_spec, None)
            self._source_scanner._ScanNode(bde_context, bde_node, auto_recurse=False)
            self.assertTrue(bde_node.scanned)

            # _PartitionTableHasPartitions rejects offset-0 GPT/APM partitions.
            offset_zero_gpt_entry = types.SimpleNamespace(
                IsDirectory=lambda: True,
                sub_file_entries=[
                    types.SimpleNamespace(
                        IsAllocated=lambda: True,
                        GetGPTPartition=lambda: types.SimpleNamespace(volume_offset=0),
                    )
                ],
            )
            resolver.Resolver.OpenFileEntry = classmethod(
                lambda _cls, _path_spec, resolver_context=None: offset_zero_gpt_entry
            )
            self.assertFalse(
                self._source_scanner._PartitionTableHasPartitions(
                    definitions.TYPE_INDICATOR_GPT, vss_raw_path_spec
                )
            )

            # Scan(auto_recurse=False) enforces _MAXIMUM_SCAN_DEPTH via parent chain.
            depth_context = source_scanner.SourceScannerContext()
            current_spec = vss_raw_path_spec
            current_node = depth_context.AddScanNode(current_spec, None)
            current_node.scanned = True
            for index in range(self._source_scanner._MAXIMUM_SCAN_DEPTH):
                current_spec = path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_GPT,
                    location=f"/p{index + 1:d}",
                    parent=current_spec,
                )
                current_node = depth_context.AddScanNode(current_spec, current_node)
                current_node.scanned = True
            current_node.scanned = False
            self._source_scanner.Scan(
                depth_context, auto_recurse=False, scan_path_spec=current_spec
            )
            self.assertTrue(current_node.scanned)
            self.assertEqual(current_node.sub_nodes, [])
        finally:
            analyzer.Analyzer.GetFileSystemTypeIndicators = original_get_file_system
            analyzer.Analyzer.GetStorageMediaImageTypeIndicators = original_get_image
            analyzer.Analyzer.GetVolumeSystemTypeIndicators = original_get_volume_system
            raw_helper.RawGlobPathSpec = original_raw_glob
            resolver.Resolver.OpenFileSystem = original_open_file_system
            resolver.Resolver.OpenFileEntry = original_open_file_entry
            tsk_partition.TSKVolumeInfoHasScannablePartitions = original_has_scannable
            pytsk3.Volume_Info = original_volume_info
            apfs_helper.APFSUnlockVolume = original_apfs_unlock

        # Iterative Scan(auto_recurse=False) on an OS directory terminates.
        test_directory = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_directory)
        directory_context = source_scanner.SourceScannerContext()
        directory_context.OpenSourcePath(test_directory)
        steps = 0
        while directory_context.GetUnscannedScanNode() is not None and steps < 5:
            self._source_scanner.Scan(directory_context, auto_recurse=False)
            steps += 1
        self.assertEqual(steps, 1)
        self.assertIsNone(directory_context.GetUnscannedScanNode())


if __name__ == "__main__":
    unittest.main()
