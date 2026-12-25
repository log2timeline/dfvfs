#!/usr/bin/env python3
"""Tests for the volume scanner objects."""

import os
import tempfile
import types
import unittest

from dfvfs.helpers import source_scanner
from dfvfs.helpers import volume_scanner
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.resolver import resolver
from dfvfs.volume import lvm_volume_system
from dfvfs.volume import tsk_volume_system
from dfvfs.volume import vshadow_volume_system

from tests import test_lib as shared_test_lib


class TestVolumeScannerMediator(volume_scanner.VolumeScannerMediator):
    """Volume scanner mediator for testing."""

    _APFS_PASSWORD = "apfs-TEST"
    _BDE_PASSWORD = "bde-TEST"
    _FVDE_PASSWORD = "fvde-TEST"

    def GetAPFSVolumeIdentifiers(self, volume_system, volume_identifiers):
        """Retrieves APFS volume identifiers.

        This method can be used to prompt the user to provide APFS volume
        identifiers.

        Args:
          volume_system (APFSVolumeSystem): volume system.
          volume_identifiers (list[str]): volume identifiers including prefix.

        Returns:
          list[str]: selected volume identifiers including prefix or None.
        """
        return volume_identifiers

    def GetLVMVolumeIdentifiers(self, volume_system, volume_identifiers):
        """Retrieves LVM volume identifiers.

        This method can be used to prompt the user to provide LVM volume
        identifiers.

        Args:
          volume_system (LVMVolumeSystem): volume system.
          volume_identifiers (list[str]): volume identifiers including prefix.

        Returns:
          list[str]: selected volume identifiers including prefix or None.
        """
        return volume_identifiers

    def GetPartitionIdentifiers(self, volume_system, volume_identifiers):
        """Retrieves partition identifiers.

        This method can be used to prompt the user to provide partition identifiers.

        Args:
          volume_system (TSKVolumeSystem): volume system.
          volume_identifiers (list[str]): volume identifiers including prefix.

        Returns:
          list[str]: selected volume identifiers including prefix or None.
        """
        return volume_identifiers

    def GetVSSStoreIdentifiers(self, volume_system, volume_identifiers):
        """Retrieves VSS store identifiers.

        This method can be used to prompt the user to provide VSS store identifiers.

        Args:
          volume_system (VShadowVolumeSystem): volume system.
          volume_identifiers (list[str]): volume identifiers including prefix.

        Returns:
          list[str]: selected volume identifiers including prefix or None.
        """
        return volume_identifiers

    def UnlockEncryptedVolume(
        self, source_scanner_object, scan_context, locked_scan_node, credentials
    ):
        """Unlocks an encrypted volume.

        This method can be used to prompt the user to provide encrypted volume
        credentials.

        Args:
          source_scanner_object (SourceScanner): source scanner.
          scan_context (SourceScannerContext): source scanner context.
          locked_scan_node (SourceScanNode): locked scan node.
          credentials (Credentials): credentials supported by the locked scan node.

        Returns:
          bool: True if the volume was unlocked.
        """
        password = None

        if locked_scan_node.type_indicator == (
            definitions.TYPE_INDICATOR_APFS_CONTAINER
        ):
            password = self._APFS_PASSWORD

        elif locked_scan_node.type_indicator == definitions.TYPE_INDICATOR_BDE:
            password = self._BDE_PASSWORD

        elif locked_scan_node.type_indicator == definitions.TYPE_INDICATOR_CS:
            password = self._FVDE_PASSWORD

        return source_scanner_object.Unlock(
            scan_context, locked_scan_node.path_spec, "password", password
        )


class _WarningMediator(TestVolumeScannerMediator):
    """Mediator that records warnings."""

    def __init__(self):
        """Initializes a warning mediator."""
        super().__init__()
        self.warnings = []

    def PrintWarning(self, warning):
        """Records a warning message."""
        self.warnings.append(warning)


class _AbortMediator(_WarningMediator):
    """Mediator that simulates KeyboardInterrupt."""

    def GetPartitionIdentifiers(self, volume_system, volume_identifiers):
        """Simulates user abort."""
        raise KeyboardInterrupt()

    def GetVolumeIdentifiers(self, volume_system, volume_identifiers):
        """Simulates user abort."""
        raise KeyboardInterrupt()

    def GetVolumeSnapshotIdentifiers(self, volume_system, volume_identifiers):
        """Simulates user abort."""
        raise KeyboardInterrupt()

    def UnlockEncryptedVolume(
        self, source_scanner_object, scan_context, locked_scan_node, credentials
    ):
        """Simulates failed unlock."""
        return False


class VolumeScannerOptionsTest(shared_test_lib.BaseTestCase):
    """Tests for the volume scanner options."""

    def testInitialize(self):
        """Tests the __init__ function."""
        test_options = volume_scanner.VolumeScannerOptions()
        self.assertIsNotNone(test_options)


class VolumeScannerTest(shared_test_lib.BaseTestCase):
    """Tests for a volume scanner."""

    # pylint: disable=protected-access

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

    def testGetPartitionIdentifiers(self):
        """Tests the _GetPartitionIdentifiers function."""
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._GetPartitionIdentifiers(None, test_options)

        scan_node = source_scanner.SourceScanNode(None)
        with self.assertRaises(errors.ScannerError):
            test_scanner._GetPartitionIdentifiers(scan_node, test_options)

    def testGetPartitionIdentifiersOnAPFS(self):
        """Tests the _GetPartitionIdentifiers function on an APFS image."""
        test_path = self._GetTestFilePath(["apfs_encrypted.dmg"])
        self._SkipIfPathNotExists(test_path)

        # Test with mediator.
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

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

        identifiers = test_scanner._GetPartitionIdentifiers(scan_node, test_options)
        self.assertEqual(len(identifiers), 1)
        self.assertEqual(identifiers, ["p1"])

        # Without a mediator, an invalid explicit partition filter raises ScannerError.
        no_mediator_scanner = volume_scanner.VolumeScanner()
        bad_options = volume_scanner.VolumeScannerOptions()
        bad_options.partitions = ["p99"]
        with self.assertRaises(errors.ScannerError):
            no_mediator_scanner._GetPartitionIdentifiers(scan_node, bad_options)

    def testGetPartitionIdentifiersOnMBR(self):
        """Tests the _GetPartitionIdentifiers function on MBR."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        # Test with mediator.
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        identifiers = test_scanner._GetPartitionIdentifiers(scan_node, test_options)
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["p1", "p5"])

        # Test without mediator.
        test_scanner = volume_scanner.VolumeScanner()
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        with self.assertRaises(errors.ScannerError):
            test_scanner._GetPartitionIdentifiers(scan_node, test_options)

        test_options.partitions = ["all"]

        identifiers = test_scanner._GetPartitionIdentifiers(scan_node, test_options)
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["p1", "p5"])

    def testGetVolumeIdentifiers(self):
        """Tests the _GetVolumeIdentifiers function."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_lvm_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, parent=test_raw_path_spec
        )
        test_volume_system = lvm_volume_system.LVMVolumeSystem()
        test_volume_system.Open(test_lvm_path_spec)

        # Test with mediator.
        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        identifiers = test_scanner._GetVolumeIdentifiers(
            test_volume_system, test_options
        )
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["lvm1", "lvm2"])

        # Test without mediator.
        test_scanner = volume_scanner.VolumeScanner()
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        with self.assertRaises(errors.ScannerError):
            test_scanner._GetVolumeIdentifiers(test_volume_system, test_options)

        test_options.volumes = ["all"]

        identifiers = test_scanner._GetVolumeIdentifiers(
            test_volume_system, test_options
        )
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["lvm1", "lvm2"])

    def testGetVolumeSnapshotIdentifiers(self):
        """Tests the _GetVolumeSnapshotIdentifiers function."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_vss_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, parent=test_raw_path_spec
        )
        test_volume_system = vshadow_volume_system.VShadowVolumeSystem()
        test_volume_system.Open(test_vss_path_spec)

        # Test with mediator.
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        identifiers = test_scanner._GetVolumeSnapshotIdentifiers(
            test_volume_system, test_options
        )
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["vss1", "vss2"])

        # Test without mediator.
        test_scanner = volume_scanner.VolumeScanner()
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        with self.assertRaises(errors.ScannerError):
            test_scanner._GetVolumeSnapshotIdentifiers(test_volume_system, test_options)

        test_options.snapshots = ["all"]

        identifiers = test_scanner._GetVolumeSnapshotIdentifiers(
            test_volume_system, test_options
        )
        self.assertEqual(len(identifiers), 2)
        self.assertEqual(identifiers, ["vss1", "vss2"])

    def testNormalizedVolumeIdentifiersMBR(self):
        """Tests the _NormalizedVolumeIdentifiers function on MBR."""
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
        test_volume_system = tsk_volume_system.TSKVolumeSystem()
        test_volume_system.Open(test_tsk_partition_path_spec)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, ["p1", "p5"], prefix="p"
        )
        self.assertEqual(volume_identifiers, ["p1", "p5"])

        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, ["1", "5"], prefix="p"
        )
        self.assertEqual(volume_identifiers, ["p1", "p5"])

        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, [1, 5], prefix="p"
        )
        self.assertEqual(volume_identifiers, ["p1", "p5"])

        # Duplicate identifiers across string/int forms are deduplicated.
        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, ["p1", "1", 1, "p5", "5"], prefix="p"
        )
        self.assertEqual(volume_identifiers, ["p1", "p5"])

        # _ScanEncryptedVolume converts post-unlock BackEndError to ScannerError.
        enc_scanner = volume_scanner.VolumeScanner()
        bde_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_BDE, parent=test_raw_path_spec
        )
        fake_scan_node = source_scanner.SourceScanNode(bde_spec)
        enc_options = volume_scanner.VolumeScannerOptions()
        enc_options.credentials = [("password", "pw")]

        def _UnlockOk(*_args, **_kwargs):
            """Simulates successful unlock."""
            return True

        def _ScanFail(*_args, **_kwargs):
            """Simulates BackEndError during post-unlock scan."""
            raise errors.BackEndError("corrupt inner volume")

        setattr(enc_scanner._source_scanner, "Unlock", _UnlockOk)
        setattr(enc_scanner._source_scanner, "Scan", _ScanFail)
        with self.assertRaises(errors.ScannerError):
            enc_scanner._ScanEncryptedVolume(
                source_scanner.SourceScannerContext(), fake_scan_node, enc_options
            )

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._NormalizedVolumeIdentifiers(
                test_volume_system, ["p3"], prefix="p"
            )

    def testNormalizedVolumeIdentifiersVSS(self):
        """Tests the _NormalizedVolumeIdentifiers function on a VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_vss_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, parent=test_raw_path_spec
        )
        test_volume_system = vshadow_volume_system.VShadowVolumeSystem()
        test_volume_system.Open(test_vss_path_spec)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, ["vss1", "vss2"], prefix="vss"
        )
        self.assertEqual(volume_identifiers, ["vss1", "vss2"])

        volume_identifiers = test_scanner._NormalizedVolumeIdentifiers(
            test_volume_system, [1, 2], prefix="vss"
        )
        self.assertEqual(volume_identifiers, ["vss1", "vss2"])

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._NormalizedVolumeIdentifiers(
                test_volume_system, ["vss3"], prefix="vss"
            )

    def testScanEncryptedVolume(self):
        """Tests the _ScanEncryptedVolume function."""
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanEncryptedVolume(scan_context, None, test_options)

        scan_node = source_scanner.SourceScanNode(None)
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanEncryptedVolume(scan_context, scan_node, test_options)

    def testScanEncryptedVolumeOnBDE(self):
        """Tests the _ScanEncryptedVolume function on a BDE image."""
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        # Test with mediator.
        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)

        self.assertEqual(len(scan_node.sub_nodes), 2)
        bde_scan_node = scan_node.sub_nodes[0]
        self.assertEqual(bde_scan_node.type_indicator, definitions.TYPE_INDICATOR_BDE)

        fat_scan_node = scan_node.sub_nodes[1]
        self.assertEqual(
            fat_scan_node.type_indicator, definitions.PREFERRED_FAT_BACK_END
        )
        test_scanner._ScanEncryptedVolume(scan_context, bde_scan_node, test_options)

        self.assertEqual(len(bde_scan_node.sub_nodes), 1)
        fat_scan_node = bde_scan_node.sub_nodes[0]
        self.assertEqual(
            fat_scan_node.type_indicator, definitions.PREFERRED_FAT_BACK_END
        )
        # Test without mediator.
        resolver.Resolver.key_chain.Empty()

        test_scanner = volume_scanner.VolumeScanner()
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)

        self.assertEqual(len(scan_node.sub_nodes), 2)
        bde_scan_node = scan_node.sub_nodes[0]
        self.assertEqual(bde_scan_node.type_indicator, definitions.TYPE_INDICATOR_BDE)

        fat_scan_node = scan_node.sub_nodes[1]
        self.assertEqual(
            fat_scan_node.type_indicator, definitions.PREFERRED_FAT_BACK_END
        )
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanEncryptedVolume(scan_context, bde_scan_node, test_options)

        test_options.credentials = [("password", "bde-TEST")]

        test_scanner._ScanEncryptedVolume(scan_context, bde_scan_node, test_options)

        self.assertEqual(len(bde_scan_node.sub_nodes), 1)
        fat_scan_node = bde_scan_node.sub_nodes[0]
        self.assertEqual(
            fat_scan_node.type_indicator, definitions.PREFERRED_FAT_BACK_END
        )

    def testScanEncryptedVolumeOnEncryptedAPFS(self):
        """Tests the _ScanEncryptedVolume function on an encrypted APFS image."""
        test_path = self._GetTestFilePath(["apfs_encrypted.dmg"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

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

        apfs_container_scan_node = scan_node.sub_nodes[0]

        # Test on volume system sub node.
        test_scanner._ScanEncryptedVolume(
            scan_context, apfs_container_scan_node.sub_nodes[0], test_options
        )

    def testScanVolume(self):
        """Tests the _ScanVolume function."""
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanVolume(scan_context, None, test_options, [])

        scan_node = source_scanner.SourceScanNode(None)
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanVolume(scan_context, scan_node, test_options, [])

    def testScanVolumeOnAPFS(self):
        """Tests the _ScanVolume function on an APFS image."""
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

        scan_node = scan_context.GetRootScanNode()
        self.assertIsNotNone(scan_node)

        apfs_container_scan_node = scan_node.sub_nodes[0].sub_nodes[0]

        # Test on volume system root node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, apfs_container_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

        # Test on volume system sub node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context,
            apfs_container_scan_node.sub_nodes[0],
            test_options,
            base_path_specs,
        )
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeOnBDE(self):
        """Tests the _ScanVolume function on a BDE image."""
        test_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

        scan_node = self._GetTestScanNode(scan_context)
        self.assertIsNotNone(scan_node)

        bde_scan_node = scan_node.sub_nodes[0]

        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, bde_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeOnEncryptedAPFS(self):
        """Tests the _ScanVolume function on an encrypted APFS image."""
        test_path = self._GetTestFilePath(["apfs_encrypted.dmg"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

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

        apfs_container_scan_node = scan_node.sub_nodes[0]

        # Test on volume system root node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, apfs_container_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

        # Test on volume system sub node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context,
            apfs_container_scan_node.sub_nodes[0],
            test_options,
            base_path_specs,
        )
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeOnLVM(self):
        """Tests the _ScanVolume function on a LVM image."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        lvm_scan_node = self._GetTestScanNode(scan_context)

        # Test on volume system root node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, lvm_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

        # Test on volume system sub node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, lvm_scan_node.sub_nodes[0], test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeOnRAW(self):
        """Tests the _ScanVolume function on a RAW image."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = scan_context.GetRootScanNode()

        base_path_specs = []
        test_scanner._ScanVolume(scan_context, scan_node, test_options, base_path_specs)
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeOnVSS(self):
        """Tests the _ScanVolume function on VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        vss_scan_node = scan_node.sub_nodes[0]

        # Test on volume system root node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, vss_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 2)

        # Test on volume system sub node.
        base_path_specs = []
        test_scanner._ScanVolume(
            scan_context, vss_scan_node.sub_nodes[0], test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

    def testScanVolumeSystemRoot(self):
        """Tests the _ScanVolumeSystemRoot function."""
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanVolumeSystemRoot(scan_context, None, test_options, [])

        scan_node = source_scanner.SourceScanNode(None)
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanVolumeSystemRoot(
                scan_context, scan_node, test_options, []
            )

    def testScanVolumeSystemRootOnAPFS(self):
        """Tests the _ScanVolumeSystemRoot function on an APFS image."""
        test_path = self._GetTestFilePath(["apfs_encrypted.dmg"])
        self._SkipIfPathNotExists(test_path)

        resolver.Resolver.key_chain.Empty()

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)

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

        apfs_container_scan_node = scan_node.sub_nodes[0]

        base_path_specs = []
        test_scanner._ScanVolumeSystemRoot(
            scan_context, apfs_container_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 1)

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanVolumeSystemRoot(
                scan_context,
                apfs_container_scan_node.sub_nodes[0],
                test_options,
                base_path_specs,
            )

    def testScanVolumeSystemRootOnGPT(self):
        """Tests the _ScanVolumeSystemRoot function on GPT."""
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        base_path_specs = []
        test_scanner._ScanVolumeSystemRoot(
            scan_context, scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 2)

    def testScanVolumeSystemRootOnMBR(self):
        """Tests the _ScanVolumeSystemRoot function on MBR."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        base_path_specs = []
        test_scanner._ScanVolumeSystemRoot(
            scan_context, scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 2)

    def testScanVolumeSystemRootOnVSS(self):
        """Tests the _ScanVolumeSystemRoot function on VSS."""
        test_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)
        test_options = volume_scanner.VolumeScannerOptions()

        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(test_path)

        test_scanner._source_scanner.Scan(scan_context)
        scan_node = self._GetTestScanNode(scan_context)

        vss_scan_node = scan_node.sub_nodes[0]

        base_path_specs = []
        test_scanner._ScanVolumeSystemRoot(
            scan_context, vss_scan_node, test_options, base_path_specs
        )
        self.assertEqual(len(base_path_specs), 2)

    def testGetBasePathSpecsOnRAW(self):
        """Tests the GetBasePathSpecs function on a RAW image."""
        test_path = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_ext_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.PREFERRED_EXT_BACK_END, location="/", parent=test_raw_path_spec
        )
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        expected_base_path_specs = [test_ext_path_spec.comparable]

        base_path_specs = test_scanner.GetBasePathSpecs(test_path)
        base_path_specs = [
            base_path_spec.comparable for base_path_spec in base_path_specs
        ]
        self.assertEqual(base_path_specs, expected_base_path_specs)

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner.GetBasePathSpecs(None)

        with self.assertRaises(errors.ScannerError):
            test_scanner.GetBasePathSpecs("/bogus")

    def testGetBasePathSpecsOnEmptyGPT(self):
        """Tests the GetBasePathSpecs function on an empty GPT image."""
        test_path = self._GetTestFilePath(["gpt_empty.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        base_path_specs = test_scanner.GetBasePathSpecs(test_path)
        self.assertEqual(len(base_path_specs), 0)

    def testGetBasePathSpecsOnMBR(self):
        """Tests the GetBasePathSpecs function on MBR."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_tsk_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p1",
            part_index=2,
            sector_size=512,
            start_offset=0x00000200,
            parent=test_raw_path_spec,
        )
        test_ext_path_spec1 = path_spec_factory.Factory.NewPathSpec(
            definitions.PREFERRED_EXT_BACK_END,
            location="/",
            parent=test_tsk_partition_path_spec,
        )
        test_tsk_partition_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK_PARTITION,
            location="/p5",
            sector_size=512,
            part_index=6,
            start_offset=0x00010600,
            parent=test_raw_path_spec,
        )
        test_ext_path_spec2 = path_spec_factory.Factory.NewPathSpec(
            definitions.PREFERRED_EXT_BACK_END,
            location="/",
            parent=test_tsk_partition_path_spec,
        )
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        expected_base_path_specs = [
            test_ext_path_spec1.comparable,
            test_ext_path_spec2.comparable,
        ]
        base_path_specs = test_scanner.GetBasePathSpecs(test_path)
        base_path_specs = [
            base_path_spec.comparable for base_path_spec in base_path_specs
        ]
        self.assertEqual(base_path_specs, expected_base_path_specs)

    def testGetBasePathSpecsOnDirectory(self):
        """Tests the GetBasePathSpecs function on a directory."""
        test_path = self._GetTestFilePath(["testdir_os"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.VolumeScanner(mediator=test_mediator)

        expected_base_path_specs = [test_os_path_spec.comparable]

        base_path_specs = test_scanner.GetBasePathSpecs(test_path)
        base_path_specs = [
            base_path_spec.comparable for base_path_spec in base_path_specs
        ]
        self.assertEqual(base_path_specs, expected_base_path_specs)


class WindowsVolumeScannerTest(shared_test_lib.BaseTestCase):
    """Tests for a Windows volume scanner."""

    # pylint: disable=protected-access

    def testScanFileSystem(self):
        """Tests the _ScanFileSystem function."""
        test_path = self._GetTestFilePath(["windows_volume.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_qcow_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_QCOW, parent=test_os_path_spec
        )
        test_tsk_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_TSK, location="/", parent=test_qcow_path_spec
        )
        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.WindowsVolumeScanner(mediator=test_mediator)

        scan_node = source_scanner.SourceScanNode(test_tsk_path_spec)

        base_path_specs = []
        test_scanner._ScanFileSystem(scan_node, base_path_specs)
        self.assertEqual(len(base_path_specs), 1)

        # Test error conditions.
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanFileSystem(None, [])

        scan_node = source_scanner.SourceScanNode(None)
        with self.assertRaises(errors.ScannerError):
            test_scanner._ScanFileSystem(scan_node, [])

    # _ScanFileSystemForWindowsDirectory is tested by testScanFileSystem.

    def testOpenFile(self):
        """Tests the OpenFile function."""
        test_path = self._GetTestFilePath(["windows_volume.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.WindowsVolumeScanner(mediator=test_mediator)

        result = test_scanner.ScanForWindowsVolume(test_path)
        self.assertTrue(result)

        file_object = test_scanner.OpenFile("C:\\Windows\\System32\\config\\syslog")
        self.assertIsNotNone(file_object)

        file_object = test_scanner.OpenFile("C:\\bogus")
        self.assertIsNone(file_object)

        location = "C:\\Windows\\System32\\config"
        if definitions.PREFERRED_NTFS_BACK_END == definitions.TYPE_INDICATOR_NTFS:
            file_object = test_scanner.OpenFile(location)
            self.assertIsNone(file_object)
        else:
            with self.assertRaises(OSError):
                test_scanner.OpenFile(location)

    def testScanForWindowsVolume(self):
        """Tests the ScanForWindowsVolume function."""
        test_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.WindowsVolumeScanner(mediator=test_mediator)

        result = test_scanner.ScanForWindowsVolume(test_path)
        self.assertFalse(result)

        test_path = self._GetTestFilePath(["windows_volume.qcow2"])
        self._SkipIfPathNotExists(test_path)

        test_mediator = TestVolumeScannerMediator()
        test_scanner = volume_scanner.WindowsVolumeScanner(mediator=test_mediator)

        result = test_scanner.ScanForWindowsVolume(test_path)
        self.assertTrue(result)

        # Test scanning an OS directory without and with a Windows subdirectory.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_directory:
            directory_scanner = volume_scanner.WindowsVolumeScanner(
                mediator=test_mediator
            )
            self.assertFalse(directory_scanner.ScanForWindowsVolume(temp_directory))

            os.mkdir(os.path.join(temp_directory, "Windows"))
            windows_directory_scanner = volume_scanner.WindowsVolumeScanner(
                mediator=test_mediator
            )
            self.assertTrue(
                windows_directory_scanner.ScanForWindowsVolume(temp_directory)
            )

    def testVolumeScannerEdgeCases(self):
        """Tests mediator dispatch, warnings, aborts, and error paths."""
        # VolumeScannerMediator.GetVolumeIdentifiers / GetVolumeSnapshotIdentifiers.
        mediator = _WarningMediator()
        apfs_volume_system = types.SimpleNamespace(
            TYPE_INDICATOR=definitions.TYPE_INDICATOR_APFS_CONTAINER
        )
        other_volume_system = types.SimpleNamespace(TYPE_INDICATOR="OTHER")
        self.assertEqual(
            mediator.GetVolumeIdentifiers(apfs_volume_system, ["apfs1"]), ["apfs1"]
        )
        self.assertIsNone(mediator.GetVolumeIdentifiers(other_volume_system, ["v1"]))
        self.assertIsNone(
            mediator.GetVolumeSnapshotIdentifiers(other_volume_system, ["s1"])
        )

        # Partition identifiers: specific selection, invalid warning, abort.
        mbr_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(mbr_path)
        scanner = volume_scanner.VolumeScanner(mediator=mediator)
        scan_context = source_scanner.SourceScannerContext()
        scan_context.OpenSourcePath(mbr_path)
        scanner._source_scanner.Scan(scan_context)
        mbr_node = scan_context.GetRootScanNode().sub_nodes[0].sub_nodes[0]

        options = volume_scanner.VolumeScannerOptions()
        options.partitions = ["p1"]
        self.assertEqual(scanner._GetPartitionIdentifiers(mbr_node, options), ["p1"])

        options.partitions = ["invalid"]
        self.assertEqual(
            scanner._GetPartitionIdentifiers(mbr_node, options), ["p1", "p5"]
        )
        self.assertTrue(mediator.warnings)

        abort_scanner = volume_scanner.VolumeScanner(mediator=_AbortMediator())
        with self.assertRaises(errors.UserAbort):
            abort_scanner._GetPartitionIdentifiers(
                mbr_node, volume_scanner.VolumeScannerOptions()
            )

        # Volume identifiers: empty, specific, invalid warning, no mediator, abort.
        empty_volume_system = types.SimpleNamespace(
            TYPE_INDICATOR=definitions.TYPE_INDICATOR_LVM,
            VOLUME_IDENTIFIER_PREFIX="lvm",
            volumes=[],
            volume_identifiers=[],
        )
        self.assertEqual(
            scanner._GetVolumeIdentifiers(
                empty_volume_system, volume_scanner.VolumeScannerOptions()
            ),
            [],
        )
        self.assertEqual(
            scanner._GetVolumeSnapshotIdentifiers(
                empty_volume_system, volume_scanner.VolumeScannerOptions()
            ),
            [],
        )

        lvm_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(lvm_path)

        lvm_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM,
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW,
                parent=path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=lvm_path
                ),
            ),
        )
        test_volume_system = lvm_volume_system.LVMVolumeSystem()
        test_volume_system.Open(lvm_path_spec)

        options = volume_scanner.VolumeScannerOptions()
        options.volumes = ["lvm1"]
        self.assertEqual(
            scanner._GetVolumeIdentifiers(test_volume_system, options), ["lvm1"]
        )

        options.volumes = ["invalid"]
        self.assertEqual(
            scanner._GetVolumeIdentifiers(test_volume_system, options), ["lvm1", "lvm2"]
        )

        test_scanner = volume_scanner.VolumeScanner()
        with self.assertRaises(errors.ScannerError):
            test_scanner._GetVolumeIdentifiers(
                test_volume_system, volume_scanner.VolumeScannerOptions()
            )

        with self.assertRaises(errors.UserAbort):
            abort_scanner._GetVolumeIdentifiers(
                test_volume_system, volume_scanner.VolumeScannerOptions()
            )

        # Snapshot identifiers: none, specific, invalid warning, abort.
        vss_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(vss_path)
        vss_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW,
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_RAW,
                parent=path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=vss_path
                ),
            ),
        )
        vss_volume_system = vshadow_volume_system.VShadowVolumeSystem()
        vss_volume_system.Open(vss_path_spec)

        options = volume_scanner.VolumeScannerOptions()
        options.snapshots = ["none"]
        self.assertEqual(
            scanner._GetVolumeSnapshotIdentifiers(vss_volume_system, options), []
        )

        options.snapshots = ["vss1"]
        self.assertEqual(
            scanner._GetVolumeSnapshotIdentifiers(vss_volume_system, options), ["vss1"]
        )

        options.snapshots = ["invalid"]
        self.assertEqual(
            scanner._GetVolumeSnapshotIdentifiers(vss_volume_system, options),
            ["vss1", "vss2"],
        )

        with self.assertRaises(errors.UserAbort):
            abort_scanner._GetVolumeSnapshotIdentifiers(
                vss_volume_system, volume_scanner.VolumeScannerOptions()
            )

        # _NormalizedVolumeIdentifiers KeyError from GetVolumeByIdentifier.
        def _RaiseKeyError(_identifier):
            """Raises KeyError."""
            raise KeyError("missing")

        key_error_volume_system = types.SimpleNamespace(
            GetVolumeByIdentifier=_RaiseKeyError
        )
        with self.assertRaises(errors.ScannerError):
            scanner._NormalizedVolumeIdentifiers(key_error_volume_system, ["v1"])

        # _ScanEncryptedVolume: missing creds, BackEndError from Unlock, locked.
        test_path_spec = fake_path_spec.FakePathSpec(location="/")
        fake_node = source_scanner.SourceScanNode(test_path_spec)
        with self.assertRaises(errors.ScannerError):
            scanner._ScanEncryptedVolume(
                scan_context, fake_node, volume_scanner.VolumeScannerOptions()
            )

        bde_path = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(bde_path)
        resolver.Resolver.key_chain.Empty()
        bde_context = source_scanner.SourceScannerContext()
        bde_context.OpenSourcePath(bde_path)
        abort_scanner._source_scanner.Scan(bde_context)
        bde_node = bde_context.GetRootScanNode().sub_nodes[0].sub_nodes[0]

        def _RaiseBackEnd(*_args, **_kwargs):
            """Raises BackEndError."""
            raise errors.BackEndError("bad cred")

        original_unlock = abort_scanner._source_scanner.Unlock
        setattr(abort_scanner._source_scanner, "Unlock", _RaiseBackEnd)
        try:
            test_options = volume_scanner.VolumeScannerOptions()
            test_options.credentials = [("password", "wrong")]
            base_path_specs = []
            abort_scanner._ScanVolume(
                bde_context, bde_node, test_options, base_path_specs
            )
            self.assertEqual(base_path_specs, [])
        finally:
            setattr(abort_scanner._source_scanner, "Unlock", original_unlock)

        # _ScanFileSystem error and APFS missing root file entry.
        with self.assertRaises(errors.ScannerError):
            scanner._ScanFileSystem(None, [])

        apfs_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS, location="/", parent=test_path_spec
        )
        apfs_scan_node = source_scanner.SourceScanNode(apfs_path_spec)
        original_open_file_entry = resolver.Resolver.OpenFileEntry
        resolver.Resolver.OpenFileEntry = classmethod(
            lambda _cls, _path_spec, resolver_context=None: None
        )
        try:
            base_path_specs = []
            scanner._ScanFileSystem(apfs_scan_node, base_path_specs)
            self.assertEqual(base_path_specs, [])
        finally:
            resolver.Resolver.OpenFileEntry = original_open_file_entry

        # _ScanSourcePathSpec catches BackEndError -> ScannerError.
        with self.assertRaises(errors.ScannerError):
            scanner._ScanSourcePathSpec(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location="/no/such/path"
                )
            )

        # _ScanVolume VSS branch with PREFERRED_NTFS_BACK_END == TSK.
        original_ntfs_back_end = definitions.PREFERRED_NTFS_BACK_END
        try:
            definitions.PREFERRED_NTFS_BACK_END = definitions.TYPE_INDICATOR_TSK
            vss_store_node = source_scanner.SourceScanNode(
                path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_VSHADOW,
                    store_index=0,
                    parent=vss_path_spec.parent,
                )
            )
            base_path_specs = []
            scanner._ScanVolume(
                scan_context,
                vss_store_node,
                volume_scanner.VolumeScannerOptions(),
                base_path_specs,
            )
            self.assertEqual(base_path_specs[0].location, "/")
        finally:
            definitions.PREFERRED_NTFS_BACK_END = original_ntfs_back_end

        # _ScanVolumeSystemRoot: VSS Open BackEndError and unsupported VS type.
        non_vss_path = self._GetTestFilePath(["mactime.body"])
        self._SkipIfPathNotExists(non_vss_path)
        test_scan_node = source_scanner.SourceScanNode(
            path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_VSHADOW,
                location="/",
                parent=path_spec_factory.Factory.NewPathSpec(
                    definitions.TYPE_INDICATOR_OS, location=non_vss_path
                ),
            )
        )
        base_path_specs = []
        scanner._ScanVolumeSystemRoot(
            scan_context,
            test_scan_node,
            volume_scanner.VolumeScannerOptions(),
            base_path_specs,
        )
        self.assertEqual(base_path_specs, [])

        with self.assertRaises(errors.ScannerError):
            scanner._ScanVolumeSystemRoot(
                scan_context,
                fake_node,
                volume_scanner.VolumeScannerOptions(),
                base_path_specs,
            )

        # SCAN_MODE_VOLUMES_ONLY and SCAN_MODE_SNAPSHOTS_ONLY on VSS image.
        vss_image_path = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(vss_image_path)
        mediator = TestVolumeScannerMediator()
        vss_scanner = volume_scanner.VolumeScanner(mediator=mediator)

        volumes_only_options = volume_scanner.VolumeScannerOptions()
        volumes_only_options.scan_mode = volumes_only_options.SCAN_MODE_VOLUMES_ONLY
        volume_specs = vss_scanner.GetBasePathSpecs(
            vss_image_path, options=volumes_only_options
        )
        self.assertEqual(len(volume_specs), 1)

        snapshots_only_options = volume_scanner.VolumeScannerOptions()
        snapshots_only_options.scan_mode = (
            snapshots_only_options.SCAN_MODE_SNAPSHOTS_ONLY
        )
        snapshots_only_options.snapshots = ["all"]
        snapshot_specs = vss_scanner.GetBasePathSpecs(
            vss_image_path, options=snapshots_only_options
        )
        self.assertEqual(len(snapshot_specs), 2)

        # VolumeScannerMediator.GetVolumeIdentifiers handles TYPE_INDICATOR_CS
        # and returns identifiers instead of None.
        cs_volume_system = types.SimpleNamespace(
            TYPE_INDICATOR=definitions.TYPE_INDICATOR_CS
        )
        self.assertEqual(
            TestVolumeScannerMediator().GetVolumeIdentifiers(
                cs_volume_system, ["cs1", "cs2"]
            ),
            ["cs1", "cs2"],
        )

        # Single-partition GPT with 0 sub-nodes does not crash _GetBasePathSpecs.
        gpt_image_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(gpt_image_path)
        gpt_context = scanner._ScanSource(gpt_image_path)
        gpt_node = gpt_context.GetRootScanNode()
        while (
            gpt_node.sub_nodes
            and gpt_node.type_indicator != definitions.TYPE_INDICATOR_GPT
        ):
            gpt_node = gpt_node.sub_nodes[0]
        self.assertEqual(gpt_node.type_indicator, definitions.TYPE_INDICATOR_GPT)
        gpt_node.sub_nodes = gpt_node.sub_nodes[:1]
        gpt_node.sub_nodes[0].sub_nodes = []
        gpt_options = volume_scanner.VolumeScannerOptions()
        gpt_options.partitions = ["p1"]
        self.assertEqual(
            scanner._GetBasePathSpecs(gpt_context, gpt_options),
            [],
        )

        # Single-volume APFS honors options.volumes = ["none"] and rejects unknown.
        apfs_image_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(apfs_image_path)
        no_mediator_scanner = volume_scanner.VolumeScanner()
        none_options = volume_scanner.VolumeScannerOptions()
        none_options.volumes = ["none"]
        self.assertEqual(
            no_mediator_scanner.GetBasePathSpecs(apfs_image_path, options=none_options),
            [],
        )

        invalid_options = volume_scanner.VolumeScannerOptions()
        invalid_options.volumes = ["apfs99"]
        with self.assertRaises(errors.ScannerError):
            no_mediator_scanner.GetBasePathSpecs(
                apfs_image_path, options=invalid_options
            )

        # With a mediator, invalid explicit options prompt the mediator
        # instead of silently scanning the single volume.
        prompt_calls = []

        class _TrackingMediator(TestVolumeScannerMediator):
            """Mediator recording APFS volume prompts."""

            def GetAPFSVolumeIdentifiers(
                self, unused_volume_system, volume_identifiers
            ):
                prompt_calls.append(list(volume_identifiers))
                return []

        tracking_scanner = volume_scanner.VolumeScanner(mediator=_TrackingMediator())
        self.assertEqual(
            tracking_scanner.GetBasePathSpecs(apfs_image_path, options=invalid_options),
            [],
        )
        self.assertEqual(prompt_calls, [["apfs1"]])

        # WindowsVolumeScanner clears stale state on a failed ScanForWindowsVolume
        # and filters VSS snapshots through _ScanFileSystem.
        windows_scanner = volume_scanner.WindowsVolumeScanner()
        windows_scanner._file_system = object()
        windows_scanner._path_resolver = object()
        windows_scanner._windows_directory = "C:\\Windows"

        non_windows_image = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(non_windows_image)
        self.assertFalse(windows_scanner.ScanForWindowsVolume(non_windows_image))
        self.assertIsNone(windows_scanner._file_system)
        self.assertIsNone(windows_scanner._path_resolver)
        self.assertIsNone(windows_scanner._windows_directory)
        self.assertIsNone(windows_scanner.OpenFile("C:\\Windows\\System32"))

        vss_options = volume_scanner.VolumeScannerOptions()
        vss_options.scan_mode = vss_options.SCAN_MODE_SNAPSHOTS_ONLY
        vss_options.snapshots = ["all"]
        self.assertEqual(
            windows_scanner.GetBasePathSpecs(vss_image_path, options=vss_options),
            [],
        )

        # Damaged APFS volume in _ScanFileSystem is skipped instead of raising.
        original_open_entry = resolver.Resolver.OpenFileEntry

        def _RaiseAPFSBackEndError(_cls, _path_spec, resolver_context=None):
            """Simulates a damaged APFS volume raising BackEndError."""
            raise errors.BackEndError("Damaged APFS root.")

        resolver.Resolver.OpenFileEntry = classmethod(_RaiseAPFSBackEndError)
        try:
            apfs_root_spec = path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_APFS,
                location="/",
                parent=fake_path_spec.FakePathSpec(location="/apfs.raw"),
            )
            apfs_node = source_scanner.SourceScanNode(apfs_root_spec)
            apfs_specs = []
            scanner._ScanFileSystem(apfs_node, apfs_specs)
            self.assertEqual(apfs_specs, [])
        finally:
            resolver.Resolver.OpenFileEntry = original_open_entry

        # Damaged APFS_CONTAINER, CS, LVM, and partition table roots in
        # _ScanVolumeSystemRoot / _GetPartitionIdentifiers return empty results
        # instead of leaking raw BackEndError.
        class _FailingVolumeSystem:
            """Synthetic volume system whose Open raises BackEndError."""

            def Open(self, _path_spec):
                """Raises BackEndError."""
                raise errors.BackEndError("Corrupt volume system.")

        original_new_volume_system = volume_scanner.volume_system_factory.Factory
        original_new_vs_method = original_new_volume_system.NewVolumeSystem
        original_new_volume_system.NewVolumeSystem = classmethod(
            lambda _cls, _type_indicator: _FailingVolumeSystem()
        )
        try:
            fake_parent = fake_path_spec.FakePathSpec(location="/corrupt.raw")
            for type_indicator in (
                definitions.TYPE_INDICATOR_APFS_CONTAINER,
                definitions.TYPE_INDICATOR_CS,
                definitions.TYPE_INDICATOR_LVM,
                definitions.TYPE_INDICATOR_GPT,
                definitions.TYPE_INDICATOR_TSK_PARTITION,
            ):
                root_spec = path_spec_factory.Factory.NewPathSpec(
                    type_indicator, location="/", parent=fake_parent
                )
                root_node = source_scanner.SourceScanNode(root_spec)
                collected_specs = []
                scanner._ScanVolumeSystemRoot(
                    source_scanner.SourceScannerContext(),
                    root_node,
                    volume_scanner.VolumeScannerOptions(),
                    collected_specs,
                )
                self.assertEqual(collected_specs, [])
        finally:
            original_new_volume_system.NewVolumeSystem = original_new_vs_method

        # WindowsVolumeScanner.ScanForWindowsVolume defaults to VOLUMES_ONLY
        # and prefers a live NTFS volume over a VSHADOW snapshot.
        observed_scan_modes = []
        opened_specs = []
        raw_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW,
            parent=path_spec_factory.Factory.NewPathSpec(
                definitions.TYPE_INDICATOR_OS, location=vss_image_path
            ),
        )
        vss_parent = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_VSHADOW, store_index=0, parent=raw_parent
        )
        vss_ntfs_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=vss_parent
        )
        live_ntfs_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_NTFS, location="\\", parent=raw_parent
        )

        class _LivePreferenceWindowsScanner(volume_scanner.WindowsVolumeScanner):
            """WindowsVolumeScanner returning a VSS snapshot before live NTFS."""

            def _ScanSource(self, _source_path):
                return types.SimpleNamespace(
                    source_type=definitions.SOURCE_TYPE_STORAGE_MEDIA_IMAGE
                )

            def _GetBasePathSpecs(self, _scan_context, options):
                observed_scan_modes.append(options.scan_mode)
                return [vss_ntfs_spec, live_ntfs_spec]

            def _ScanFileSystemForWindowsDirectory(self, _path_resolver):
                self._windows_directory = "C:\\Windows"
                return True

        original_open_fs = resolver.Resolver.OpenFileSystem
        fake_fs = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_NTFS,
            GetFileEntryByPathSpec=lambda _ps: None,
            GetRootFileEntry=lambda: None,
        )

        # pylint: disable=unused-argument
        def _RecordOpenFS(_cls, path_spec, resolver_context=None):
            """Records the selected file system path spec."""
            opened_specs.append(path_spec)
            return fake_fs

        resolver.Resolver.OpenFileSystem = classmethod(_RecordOpenFS)
        try:
            pref_scanner = _LivePreferenceWindowsScanner()
            self.assertTrue(pref_scanner.ScanForWindowsVolume(vss_image_path))
            self.assertEqual(
                observed_scan_modes,
                [volume_scanner.VolumeScannerOptions.SCAN_MODE_VOLUMES_ONLY],
            )
            self.assertEqual(opened_specs, [live_ntfs_spec])
        finally:
            resolver.Resolver.OpenFileSystem = original_open_fs


if __name__ == "__main__":
    unittest.main()
