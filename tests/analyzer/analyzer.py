#!/usr/bin/env python3
"""Tests for the format analyzer."""

import bz2
import io
import unittest
import zipfile

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.analyzer import tsk_analyzer_helper
from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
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


class _NoTypeHelper(analyzer_helper.AnalyzerHelper):
    """Helper missing TYPE_INDICATOR."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])


class _NoCategoriesHelper(analyzer_helper.AnalyzerHelper):
    """Helper missing FORMAT_CATEGORIES."""

    TYPE_INDICATOR = "NO_CAT"


class _BaseHelper(analyzer_helper.AnalyzerHelper):
    """Minimal valid helper using default methods."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])
    TYPE_INDICATOR = "BASE_TEST"


class _DisabledHelper(analyzer_helper.AnalyzerHelper):
    """Disabled helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])
    TYPE_INDICATOR = "DISABLED_TEST"

    def IsEnabled(self):
        """Returns False."""
        return False


class _RemainderMatchHelper(analyzer_helper.AnalyzerHelper):
    """Remainder helper that always matches."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])
    TYPE_INDICATOR = "REMAINDER_TEST"

    def AnalyzeFileObject(self, file_object):
        """Returns its type indicator."""
        return self.TYPE_INDICATOR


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

        # Changing PREFERRED_NTFS_BACK_END (including None -> TSK where
        # TSKAnalyzerHelper.IsEnabled() stays True) invalidates the cache.
        original_ntfs_back_end = definitions.PREFERRED_NTFS_BACK_END
        try:
            definitions.PREFERRED_NTFS_BACK_END = None
            self.assertNotIn(
                definitions.TYPE_INDICATOR_TSK,
                analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec),
            )
            definitions.PREFERRED_NTFS_BACK_END = definitions.TYPE_INDICATOR_TSK
            self.assertEqual(
                analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec),
                [definitions.TYPE_INDICATOR_TSK],
            )
        finally:
            definitions.PREFERRED_NTFS_BACK_END = original_ntfs_back_end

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

        # Changing PREFERRED_NTFS_BACK_END (including None -> TSK where
        # TSKAnalyzerHelper.IsEnabled() stays True) invalidates the cache.
        original_ntfs_back_end = definitions.PREFERRED_NTFS_BACK_END
        try:
            definitions.PREFERRED_NTFS_BACK_END = None
            self.assertNotIn(
                definitions.TYPE_INDICATOR_TSK,
                analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec),
            )
            definitions.PREFERRED_NTFS_BACK_END = definitions.TYPE_INDICATOR_TSK
            self.assertEqual(
                analyzer.Analyzer.GetFileSystemTypeIndicators(path_spec),
                [definitions.TYPE_INDICATOR_TSK],
            )
        finally:
            definitions.PREFERRED_NTFS_BACK_END = original_ntfs_back_end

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

    def testGetStorageMediaImageTypeIndicatorsSGZIP(self):
        """Tests the GetStorageMediaImageTypeIndicator function on a .sgz file."""
        test_file = self._GetTestFilePath(["ext2.sgz"])
        self._SkipIfPathNotExists(test_file)

        path_spec = os_path_spec.OSPathSpec(location=test_file)

        expected_type_indicators = [definitions.TYPE_INDICATOR_SGZIP]
        type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
            path_spec
        )
        self.assertEqual(type_indicators, expected_type_indicators)

        for file_data, expected_type_indicators in (
            # Image with a block size of 16.
            (
                b"sgz\x10\x00\x00\x00gzip" + bytes(1024) + b"sgzidx",
                [definitions.TYPE_INDICATOR_SGZIP],
            ),
            # File without an index.
            (b"sgz\x00\x04\x00\x00gzip" + bytes(1024), []),
            # File without a file header.
            (bytes(1024) + b"sgzidx", []),
            # File with an unsupported compression method.
            (b"sgz\x00\x04\x00\x00lzma" + bytes(1024) + b"sgzidx", []),
            # File that only contains the signature of the index.
            (b"sgzidx", []),
            # File with the minimum size.
            (
                b"sgz\x00\x04\x00\x00gzip" + bytes(12) + b"sgzidx",
                [definitions.TYPE_INDICATOR_SGZIP],
            ),
            # File smaller than the minimum size.
            (b"sgz\x00\x04\x00\x00gzip" + bytes(11) + b"sgzidx", []),
        ):
            with self.subTest(file_size=len(file_data), file_data=file_data[:11]):
                resolver_context = context.Context()
                path_spec = fake_path_spec.FakePathSpec(location="/image.sgz")
                file_object = fake_file_io.FakeFile(
                    resolver_context, path_spec, file_data
                )
                file_object.Open()
                resolver_context.CacheFileObject(path_spec, file_object)

                type_indicators = analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
                    path_spec, resolver_context=resolver_context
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

    def testAnalyzerEdgeCasesAndHelpers(self):
        """Tests analyzer helper base class, disabled/remainder helpers, and TSK
        helper."""
        # AnalyzerHelper validation and default methods.
        with self.assertRaises(ValueError):
            _NoTypeHelper()
        with self.assertRaises(ValueError):
            _NoCategoriesHelper()

        base_helper = _BaseHelper()
        self.assertIsNone(base_helper.GetFormatSpecification())
        with self.assertRaises(errors.NotSupported):
            base_helper.AnalyzeFileObject(None)

        # Deregister unknown helper raises KeyError.
        with self.assertRaises(KeyError):
            analyzer.Analyzer.DeregisterHelper(base_helper)

        # Disabled helper and remainder helper returning a type indicator.
        disabled_helper = _DisabledHelper()
        remainder_helper = _RemainderMatchHelper()
        analyzer.Analyzer.RegisterHelper(disabled_helper)
        analyzer.Analyzer.RegisterHelper(remainder_helper)
        try:
            test_file = self._GetTestFilePath(["mactime.body"])
            self._SkipIfPathNotExists(test_file)
            path_spec = os_path_spec.OSPathSpec(location=test_file)
            indicators = analyzer.Analyzer.GetArchiveTypeIndicators(path_spec)
            self.assertIn("REMAINDER_TEST", indicators)
        finally:
            analyzer.Analyzer.DeregisterHelper(disabled_helper)
            analyzer.Analyzer.DeregisterHelper(remainder_helper)

        # Signature with offset=None (NO_OFFSET) in _GetSignatureScanner.
        specification_store = specification.FormatSpecificationStore()
        format_specification = specification.FormatSpecification("NO_OFF")
        format_specification.AddNewSignature(b"MAGIC", offset=None)
        specification_store.AddSpecification(format_specification)
        no_offset_scanner = analyzer.Analyzer._GetSignatureScanner(specification_store)
        self.assertIsNotNone(no_offset_scanner)

        # AddNewSpecification registers subsequent AddNewSignature entries.
        new_store = specification.FormatSpecificationStore()
        new_spec = new_store.AddNewSpecification("ADDED_FMT")
        new_spec.AddNewSignature(b"ABCD", offset=0)
        self.assertIsNotNone(new_spec.signatures[0].identifier)
        self.assertIs(
            new_store.GetSpecificationBySignature(new_spec.signatures[0].identifier),
            new_spec,
        )
        self.assertIsNotNone(analyzer.Analyzer._GetSignatureScanner(new_store))

        # Cached FileIO offset is preserved across Analyzer calls.
        offset_context = context.Context()
        empty_bz2 = bz2.compress(b"")
        bz2_spec = fake_path_spec.FakePathSpec(location="/empty.bz2")
        bz2_file = fake_file_io.FakeFile(offset_context, bz2_spec, empty_bz2)
        bz2_file.Open()
        bz2_file.seek(5)
        offset_context.CacheFileObject(bz2_spec, bz2_file)
        self.assertEqual(
            analyzer.Analyzer.GetCompressedStreamTypeIndicators(
                bz2_spec, resolver_context=offset_context
            ),
            [definitions.TYPE_INDICATOR_BZIP2],
        )
        self.assertEqual(bz2_file.get_offset(), 5)

        # Empty ZIP archive is detected as ZIP.
        empty_zip_buffer = io.BytesIO()
        with zipfile.ZipFile(empty_zip_buffer, "w"):
            pass
        zip_spec = fake_path_spec.FakePathSpec(location="/empty.zip")
        zip_file = fake_file_io.FakeFile(
            offset_context, zip_spec, empty_zip_buffer.getvalue()
        )
        zip_file.Open()
        offset_context.CacheFileObject(zip_spec, zip_file)
        self.assertEqual(
            analyzer.Analyzer.GetArchiveTypeIndicators(
                zip_spec, resolver_context=offset_context
            ),
            [definitions.TYPE_INDICATOR_ZIP],
        )

        # EWF images are storage media images, not archives.
        ewf_file = self._GetTestFilePath(["ext2.E01"])
        self._SkipIfPathNotExists(ewf_file)
        ewf_spec = os_path_spec.OSPathSpec(location=ewf_file)
        self.assertNotIn(
            definitions.TYPE_INDICATOR_EWF,
            analyzer.Analyzer.GetArchiveTypeIndicators(ewf_spec),
        )

        # Additional analyzer helpers: APFS container, CPIO, and LUKSv2.
        apfs_file = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(apfs_file)
        apfs_spec = os_path_spec.OSPathSpec(location=apfs_file)
        self.assertEqual(
            analyzer.Analyzer.GetVolumeSystemTypeIndicators(apfs_spec),
            [definitions.TYPE_INDICATOR_APFS_CONTAINER],
        )

        cpio_file = self._GetTestFilePath(["syslog.newc.cpio"])
        self._SkipIfPathNotExists(cpio_file)
        cpio_spec = os_path_spec.OSPathSpec(location=cpio_file)
        self.assertEqual(
            analyzer.Analyzer.GetArchiveTypeIndicators(cpio_spec),
            [definitions.TYPE_INDICATOR_CPIO],
        )

        luks2_file = self._GetTestFilePath(["luks2.raw"])
        self._SkipIfPathNotExists(luks2_file)
        luks2_spec = os_path_spec.OSPathSpec(location=luks2_file)
        self.assertEqual(
            analyzer.Analyzer.GetVolumeSystemTypeIndicators(luks2_spec),
            [definitions.TYPE_INDICATOR_LUKSDE],
        )

        # TSKAnalyzerHelper with all PREFERRED_*_BACK_END set to TSK.
        tsk_helper = tsk_analyzer_helper.TSKAnalyzerHelper()
        originals = (
            definitions.PREFERRED_FAT_BACK_END,
            definitions.PREFERRED_NTFS_BACK_END,
            definitions.PREFERRED_HFS_BACK_END,
            definitions.PREFERRED_EXT_BACK_END,
        )
        try:
            definitions.PREFERRED_FAT_BACK_END = definitions.TYPE_INDICATOR_TSK
            definitions.PREFERRED_NTFS_BACK_END = definitions.TYPE_INDICATOR_TSK
            definitions.PREFERRED_HFS_BACK_END = definitions.TYPE_INDICATOR_TSK
            definitions.PREFERRED_EXT_BACK_END = definitions.TYPE_INDICATOR_TSK
            tsk_specification = tsk_helper.GetFormatSpecification()
            self.assertGreaterEqual(len(tsk_specification.signatures), 9)
        finally:
            (
                definitions.PREFERRED_FAT_BACK_END,
                definitions.PREFERRED_NTFS_BACK_END,
                definitions.PREFERRED_HFS_BACK_END,
                definitions.PREFERRED_EXT_BACK_END,
            ) = originals

        # Toggling IsEnabled() on a registered helper takes effect immediately.
        class _ToggleHelper(analyzer_helper.AnalyzerHelper):
            """Analyzer helper whose IsEnabled() toggles dynamically."""

            FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])
            TYPE_INDICATOR = "TOGGLE_TEST"

            def __init__(self):
                super().__init__()
                self.enabled = True

            def AnalyzeFileObject(self, file_object):
                return self.TYPE_INDICATOR

            def IsEnabled(self):
                return self.enabled

        toggle_helper = _ToggleHelper()
        analyzer.Analyzer.RegisterHelper(toggle_helper)
        try:
            self.assertIn(
                "TOGGLE_TEST", analyzer.Analyzer.GetArchiveTypeIndicators(cpio_spec)
            )
            toggle_helper.enabled = False
            self.assertNotIn(
                "TOGGLE_TEST", analyzer.Analyzer.GetArchiveTypeIndicators(cpio_spec)
            )
        finally:
            analyzer.Analyzer.DeregisterHelper(toggle_helper)

        # BZIP2 rejects payloads missing a valid BZh[1-9] header, and PHDI
        # detects CRLF-terminated XML headers (offset 0x28).
        for location, payload, expected in (
            ("/not_bz2_1", b"XXXX\x31\x41\x59\x26\x53\x59", []),
            ("/not_bz2_2", b"BZh0\x31\x41\x59\x26\x53\x59", []),
            (
                "/real_bz2",
                b"BZh9\x31\x41\x59\x26\x53\x59",
                [definitions.TYPE_INDICATOR_BZIP2],
            ),
        ):
            fake_context = context.Context()
            fake_spec = fake_path_spec.FakePathSpec(location=location)
            fake_io = fake_file_io.FakeFile(fake_context, fake_spec, payload)
            fake_io.Open()
            fake_context.CacheFileObject(fake_spec, fake_io)
            try:
                self.assertEqual(
                    analyzer.Analyzer.GetCompressedStreamTypeIndicators(
                        fake_spec, resolver_context=fake_context
                    ),
                    expected,
                )
            finally:
                fake_io.close()
                fake_context.Empty()

        phdi_context = context.Context()
        phdi_crlf = (
            b"<?xml version='1.0' encoding='UTF-8'?>\r\n"
            b'<Parallels_disk_image Version="1.0">'
        )
        phdi_spec = fake_path_spec.FakePathSpec(location="/DiskDescriptor.xml")
        phdi_io = fake_file_io.FakeFile(phdi_context, phdi_spec, phdi_crlf)
        phdi_io.Open()
        phdi_context.CacheFileObject(phdi_spec, phdi_io)
        try:
            self.assertEqual(
                analyzer.Analyzer.GetStorageMediaImageTypeIndicators(
                    phdi_spec, resolver_context=phdi_context
                ),
                [definitions.TYPE_INDICATOR_PHDI],
            )
        finally:
            phdi_io.close()
            phdi_context.Empty()


if __name__ == "__main__":
    unittest.main()
