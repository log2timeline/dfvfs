#!/usr/bin/env python3
"""Tests for the format analyzer."""

import unittest

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import fake_path_spec
from dfvfs.path import gzip_path_spec
from dfvfs.path import os_path_spec
from dfvfs.path import qcow_path_spec
from dfvfs.path import raw_path_spec
from dfvfs.path import tsk_partition_path_spec
from dfvfs.path import vshadow_path_spec
from dfvfs.resolver import context

from tests import test_lib as shared_test_lib


class TestAnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """Analyzer helper for testing."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_VOLUME_SYSTEM])

    TYPE_INDICATOR = "test"

    # pylint: disable=redundant-returns-doc,unused-argument
    def AnalyzeFileObject(self, file_object):
        """Retrieves the format specification.

        This is the fall through implementation that raises a RuntimeError.

        Args:
          file_object (FileIO): file-like object.

        Returns:
          str: type indicator if the file-like object contains a supported format
              or None otherwise.
        """
        return None


class AnalyzerTest(shared_test_lib.BaseTestCase):
    """Format analyzer tests."""

    # pylint: disable=protected-access

    def testFlushCache(self):
        """Tests the _FlushCache function."""
        analyzer.Analyzer._FlushCache(definitions.FORMAT_CATEGORIES)

    def testGetSignatureScanner(self):
        """Tests the _GetSignatureScanner function."""
        specification_store = specification.FormatSpecificationStore()

        signature_scanner = analyzer.Analyzer._GetSignatureScanner(specification_store)
        self.assertIsNotNone(signature_scanner)

    def testGetSpecificationStore(self):
        """Tests the _GetSpecificationStore function."""
        specification_store = analyzer.Analyzer._GetSpecificationStore(
            definitions.FORMAT_CATEGORY_VOLUME_SYSTEM
        )
        self.assertIsNotNone(specification_store)

    # TODO: add tests for _GetTypeIndicators

    def testHelperRegistration(self):
        """Tests the DeregisterHelper and RegisterHelper functions."""
        test_helper = TestAnalyzerHelper()

        number_of_helpers = len(analyzer.Analyzer._analyzer_helpers)

        analyzer.Analyzer.RegisterHelper(test_helper)
        self.assertEqual(
            len(analyzer.Analyzer._analyzer_helpers), number_of_helpers + 1
        )
        with self.assertRaises(KeyError):
            analyzer.Analyzer.RegisterHelper(test_helper)

        analyzer.Analyzer.DeregisterHelper(test_helper)
        self.assertEqual(len(analyzer.Analyzer._analyzer_helpers), number_of_helpers)

    def testGetArchiveTypeIndicatorsTAR(self):
        """Tests the GetArchiveTypeIndicators function on a .tar file."""
        test_file = self._GetTestFilePath(["tar", "syslog.tar"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_TAR]
        type_indicators = analyzer.Analyzer.GetArchiveTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetArchiveTypeIndicatorsZIP(self):
        """Tests the GetArchiveTypeIndicators function on a .zip file."""
        test_file = self._GetTestFilePath(["zip", "syslog.zip"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_ZIP]
        type_indicators = analyzer.Analyzer.GetArchiveTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetCompressedStreamTypeIndicatorsBZIP2(self):
        """Tests the GetCompressedStreamTypeIndicators function on a .bz2 file."""
        test_file = self._GetTestFilePath(["syslog.bz2"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_BZIP2]
        type_indicators = analyzer.Analyzer.GetCompressedStreamTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetCompressedStreamTypeIndicatorsGZIP(self):
        """Tests the GetCompressedStreamTypeIndicators function on a .gz file."""
        test_file = self._GetTestFilePath(["syslog.gz"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_GZIP]
        type_indicators = analyzer.Analyzer.GetCompressedStreamTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetCompressedStreamTypeIndicatorsGZIPUnsupported(self):
        """Tests the GetCompressedStreamTypeIndicators function on non-gzip data."""
        test_data_values = [
            # Data with a gzip signature and an unsupported compression method.
            (
                b"\x1f\x8b\x0b\x81\x34\x45\xcf\x01\x00\x00\x00\x00\xbd\x19"
                b"\x2f\xb3\x46\x9f\xce\x01\x00\x00\x00\x00\x00\x00\x00\x00"
            ),
            # Data with a gzip signature and reserved flags set.
            (
                b"\x1f\x8b\x08\xe0\x00\x00\x00\x00\x00\x03\x03\x00\x00\x00"
                b"\x00\x00\x00\x00\x00\x00"
            ),
        ]

        for test_data in test_data_values:
            resolver_context = context.Context()
            path_spec = fake_path_spec.FakePathSpec(location="/test.gz")
            file_object = fake_file_io.FakeFile(resolver_context, path_spec, test_data)
            file_object.Open()
            resolver_context.CacheFileObject(path_spec, file_object)

            type_indicators = analyzer.Analyzer.GetCompressedStreamTypeIndicators(
                path_spec, resolver_context=resolver_context
            )
            self.assertEqual(type_indicators, [])

    def testGetCompressedStreamTypeIndicatorsXZ(self):
        """Tests the GetCompressedStreamTypeIndicators function on a .xz file."""
        test_file = self._GetTestFilePath(["syslog.xz"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_XZ]
        type_indicators = analyzer.Analyzer.GetCompressedStreamTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetCompressedArchiveTypeIndicators(self):
        """Tests the GetCompressedStreamTypeIndicators function on a .tgz file."""
        test_file = self._GetTestFilePath(["syslog.tgz"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_GZIP]
        type_indicators = analyzer.Analyzer.GetCompressedStreamTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

        path_spec = gzip_path_spec.GzipPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.TYPE_INDICATOR_TAR]
        type_indicators = analyzer.Analyzer.GetArchiveTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicators(self):
        """Tests the GetFileSystemTypeIndicators function on a .qcow2 file."""
        test_file = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)
        path_spec = vshadow_path_spec.VShadowPathSpec(store_index=1, parent=path_spec)

        expected_type_indicators = [definitions.PREFERRED_NTFS_BACK_END]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsEXT2(self):
        """Tests the GetFileSystemTypeIndicators function on ext2."""
        test_file = self._GetTestFilePath(["ext2.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.PREFERRED_EXT_BACK_END]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsFAT12(self):
        """Tests the GetFileSystemTypeIndicators function on FAT-12."""
        test_file = self._GetTestFilePath(["fat12.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.PREFERRED_FAT_BACK_END]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsISO9660(self):
        """Tests the GetFileSystemTypeIndicators function on ISO-9660."""
        test_file = self._GetTestFilePath(["iso9660.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.TYPE_INDICATOR_TSK]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsHFSPlus(self):
        """Tests the GetFileSystemTypeIndicators function on HFS+."""
        test_file = self._GetTestFilePath(["hfsplus.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.PREFERRED_HFS_BACK_END]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsNTFS(self):
        """Tests the GetFileSystemTypeIndicators function on NTFS."""
        test_file = self._GetTestFilePath(["ntfs.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.PREFERRED_NTFS_BACK_END]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetFileSystemTypeIndicatorsXFS(self):
        """Tests the GetFileSystemTypeIndicators function on XFS."""
        test_file = self._GetTestFilePath(["xfs.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.TYPE_INDICATOR_XFS]
        type_indicators = analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsEWF(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a .E01 file."""
        test_file = self._GetTestFilePath(["ext2.E01"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_EWF]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsMODI(self):
        """Tests the GetStorageMediaImageTypeIndicator function on MODI files."""
        test_file = self._GetTestFilePath(["hfsplus_zlib.dmg"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_MODI]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

        test_file = self._GetTestFilePath(["hfsplus.sparseimage"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_MODI]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsPHDI(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a .vmdk file."""
        test_file = self._GetTestFilePath(["hfsplus.hdd", "DiskDescriptor.xml"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_PHDI]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsQCOW(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a .qcow2 file."""
        test_file = self._GetTestFilePath(["ext2.qcow2"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_QCOW]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsVHDI(self):
        """Tests the GetStorageMediaImageTypeIndicator function on .vhd[x] files."""
        test_file = self._GetTestFilePath(["ext2.vhd"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_VHDI]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

        test_file = self._GetTestFilePath(["ext2.vhdx"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_VHDI]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsVMDK(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a .vmdk file."""
        test_file = self._GetTestFilePath(["ext2.vmdk"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_VMDK]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetStorageMediaImageTypeIndicatorsBodyFile(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a bodyfile."""
        test_file = self._GetTestFilePath(["mactime.body"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = []
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsAPM(self):
        """Tests the GetVolumeSystemTypeIndicators function on APM partitions."""
        test_file = self._GetTestFilePath(["apm.dmg"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.PREFERRED_APM_BACK_END]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsBDE(self):
        """Tests the GetVolumeSystemTypeIndicators function on a BDE ToGo drive."""
        test_file = self._GetTestFilePath(["bdetogo.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_BDE]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsCS(self):
        """Tests the GetVolumeSystemTypeIndicators function on Core Storage."""
        test_file = self._GetTestFilePath(["fvdetest.qcow2"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = qcow_path_spec.QCOWPathSpec(parent=path_spec)
        path_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location="/p1", parent=path_spec
        )
        expected_type_indicators = [definitions.TYPE_INDICATOR_CS]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsGPT(self):
        """Tests the GetVolumeSystemTypeIndicators function on a GPT volume."""
        test_file = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.PREFERRED_GPT_BACK_END]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsLUKS(self):
        """Tests the GetVolumeSystemTypeIndicators function on a LUKS volume."""
        test_file = self._GetTestFilePath(["luks1.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_LUKSDE]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsLVM(self):
        """Tests the GetVolumeSystemTypeIndicators function on a LVM volume."""
        test_file = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_LVM]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)

    def testGetVolumeSystemTypeIndicatorsVSS(self):
        """Tests the GetVolumeSystemTypeIndicators function on a VSS volume."""
        test_file = self._GetTestFilePath(["vss.raw"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)
        path_spec = raw_path_spec.RawPathSpec(parent=path_spec)

        expected_type_indicators = [definitions.TYPE_INDICATOR_VSHADOW]
        type_indicators = analyzer.Analyzer.GetVolumeSystemTypeIndicators(path_spec)
        self.assertEqual(type_indicators, expected_type_indicators)


if __name__ == "__main__":
    unittest.main()
