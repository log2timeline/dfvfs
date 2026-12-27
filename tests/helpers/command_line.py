#!/usr/bin/env python3
"""Tests for the helpers for command line tools."""

import getpass
import io
import os
import sys
import types
import unittest

try:
    import win32console
except ImportError:
    win32console = None

from dfvfs.helpers import command_line
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.volume import apfs_volume_system
from dfvfs.volume import gpt_volume_system
from dfvfs.volume import lvm_volume_system
from dfvfs.volume import tsk_volume_system
from dfvfs.volume import vshadow_volume_system

from tests import test_lib as shared_test_lib


class CLIInputReaderTest(shared_test_lib.BaseTestCase):
    """Tests for the command line interface input reader interface."""

    def testInitialize(self):
        """Tests the __init__ function."""
        input_reader = command_line.CLIInputReader()
        self.assertIsNotNone(input_reader)


class FileObjectInputReaderTest(shared_test_lib.BaseTestCase):
    """Tests for the file object command line interface input reader."""

    _TEST_DATA = (
        b"A first string\n"
        b"A 2nd string\n"
        b"\xc3\xberi\xc3\xb0ja string\n"
        b"\xff\xfef\x00j\x00\xf3\x00r\x00\xf0\x00a\x00 \x00b\x00a\x00n\x00d\x00"
    )

    def testReadAscii(self):
        """Tests the Read function with ASCII encoding."""
        file_object = io.BytesIO(self._TEST_DATA)
        input_reader = command_line.FileObjectInputReader(file_object, encoding="ascii")

        string = input_reader.Read()
        self.assertEqual(string, "A first string\n")

        string = input_reader.Read()
        self.assertEqual(string, "A 2nd string\n")

        # UTF-8 string with non-ASCII characters.
        string = input_reader.Read()
        self.assertEqual(string, "\ufffd\ufffdri\ufffd\ufffdja string\n")

        # UTF-16 string with non-ASCII characters.
        string = input_reader.Read()
        expected_string = (
            "\ufffd\ufffdf\x00j\x00\ufffd\x00r\x00\ufffd\x00a\x00 "
            "\x00b\x00a\x00n\x00d\x00"
        )
        self.assertEqual(string, expected_string)

    def testReadUtf8(self):
        """Tests the Read function with UTF-8 encoding."""
        file_object = io.BytesIO(self._TEST_DATA)
        input_reader = command_line.FileObjectInputReader(file_object)

        string = input_reader.Read()
        self.assertEqual(string, "A first string\n")

        string = input_reader.Read()
        self.assertEqual(string, "A 2nd string\n")

        # UTF-8 string with non-ASCII characters.
        string = input_reader.Read()
        self.assertEqual(string, "þriðja string\n")

        # UTF-16 string with non-ASCII characters.
        string = input_reader.Read()
        expected_string = (
            "\ufffd\ufffdf\x00j\x00\ufffd\x00r\x00\ufffd\x00a\x00 "
            "\x00b\x00a\x00n\x00d\x00"
        )
        self.assertEqual(string, expected_string)


class StdinInputReaderTest(shared_test_lib.BaseTestCase):
    """Tests for the stdin command line interface input reader."""

    def testInitialize(self):
        """Tests the __init__ function."""
        input_reader = command_line.StdinInputReader()
        self.assertIsNotNone(input_reader)


class CLIOutputWriter(shared_test_lib.BaseTestCase):
    """Tests for the command line interface output writer interface."""

    def testInitialize(self):
        """Tests the __init__ function."""
        test_writer = command_line.CLIOutputWriter()
        self.assertIsNotNone(test_writer)


class FileObjectOutputWriterTest(shared_test_lib.BaseTestCase):
    """Tests for the file object command line interface output writer."""

    def _ReadOutput(self, file_object):
        """Reads all output added since the last call to ReadOutput.

        Args:
          file_object (file): file-like object.

        Returns:
          str: output data.
        """
        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        file_object.seek(0, os.SEEK_SET)
        file_object.truncate(0)
        return output_data

    def testWriteAscii(self):
        """Tests the Write function with ASCII encoding."""
        file_object = io.BytesIO()
        output_writer = command_line.FileObjectOutputWriter(
            file_object, encoding="ascii"
        )

        output_writer.Write("A first string\n")

        byte_stream = self._ReadOutput(file_object)
        self.assertEqual(byte_stream, b"A first string\n")

        # Unicode string with non-ASCII characters.
        output_writer.Write("þriðja string\n")

        byte_stream = self._ReadOutput(file_object)
        self.assertEqual(byte_stream, b"?ri?ja string\n")

    def testWriteUtf8(self):
        """Tests the Write function with UTF-8 encoding."""
        file_object = io.BytesIO()
        output_writer = command_line.FileObjectOutputWriter(file_object)

        output_writer.Write("A first string\n")

        byte_stream = self._ReadOutput(file_object)
        self.assertEqual(byte_stream, b"A first string\n")

        # Unicode string with non-ASCII characters.
        output_writer.Write("þriðja string\n")

        byte_stream = self._ReadOutput(file_object)
        self.assertEqual(byte_stream, b"\xc3\xberi\xc3\xb0ja string\n")


class StdoutOutputWriterTest(shared_test_lib.BaseTestCase):
    """Tests for the stdout command line interface output writer."""

    def testWriteAscii(self):
        """Tests the Write function with ASCII encoding."""
        captured = io.StringIO()
        original_stdout = sys.stdout
        sys.stdout = captured
        try:
            output_writer = command_line.StdoutOutputWriter(encoding="ascii")
            output_writer.Write("A first string\n")
            output_writer.Flush()
        finally:
            sys.stdout = original_stdout
        self.assertEqual(captured.getvalue(), "A first string\n")


class CLITabularTableViewTest(shared_test_lib.BaseTestCase):
    """Tests for the command line tabular table view class."""

    # pylint: disable=protected-access

    def testAddRowAndWrite(self):
        """Tests AddRow and Write with valid and invalid rows."""
        table_view = command_line.CLITabularTableView(column_names=["Col1", "Col2"])
        table_view.AddRow(["a", 123])

        with self.assertRaises(ValueError):
            table_view.AddRow(["only_one"])

        file_object = io.BytesIO()
        output_writer = command_line.FileObjectOutputWriter(file_object)
        output_writer.Flush()
        table_view.Write(output_writer)

        file_object.seek(0, os.SEEK_SET)
        output = file_object.read()
        self.assertIn(b"Col1", output)
        self.assertIn(b"123", output)

        # Table without column headers.
        test_table_view = command_line.CLITabularTableView()
        test_table_view._column_sizes = [0, 0]
        test_table_view.AddRow(["x", "y"])
        self.assertEqual(len(test_table_view._rows), 1)


class CLIVolumeScannerMediatorTest(shared_test_lib.BaseTestCase):
    """Tests for the command line volume scanner mediator."""

    # pylint: disable=protected-access

    def testFormatHumanReadableSize(self):
        """Tests the _FormatHumanReadableSize function."""
        test_mediator = command_line.CLIVolumeScannerMediator()

        expected_size_string = "1000 B"
        size_string = test_mediator._FormatHumanReadableSize(1000)
        self.assertEqual(size_string, expected_size_string)

        expected_size_string = "1.0KiB / 1.0kB (1024 B)"
        size_string = test_mediator._FormatHumanReadableSize(1024)
        self.assertEqual(size_string, expected_size_string)

        expected_size_string = "976.6KiB / 1.0MB (1000000 B)"
        size_string = test_mediator._FormatHumanReadableSize(1000000)
        self.assertEqual(size_string, expected_size_string)

        expected_size_string = "1.0MiB / 1.0MB (1048576 B)"
        size_string = test_mediator._FormatHumanReadableSize(1048576)
        self.assertEqual(size_string, expected_size_string)

    def testParseVolumeIdentifiersString(self):
        """Tests the _ParseVolumeIdentifiersString function."""
        test_mediator = command_line.CLIVolumeScannerMediator()

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("")
        self.assertEqual(volume_identifiers, [])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("all")
        self.assertEqual(volume_identifiers, ["all"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("v1")
        self.assertEqual(volume_identifiers, ["v1"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("1")
        self.assertEqual(volume_identifiers, ["v1"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("1,3")
        self.assertEqual(volume_identifiers, ["v1", "v3"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("1..3")
        self.assertEqual(volume_identifiers, ["v1", "v2", "v3"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("v1..v3")
        self.assertEqual(volume_identifiers, ["v1", "v2", "v3"])

        volume_identifiers = test_mediator._ParseVolumeIdentifiersString("1..3,5")
        self.assertEqual(volume_identifiers, ["v1", "v2", "v3", "v5"])

        with self.assertRaises(ValueError):
            test_mediator._ParseVolumeIdentifiersString("bogus")

        with self.assertRaises(ValueError):
            test_mediator._ParseVolumeIdentifiersString("1..bogus")

        # Multiple comma-separated ranges cannot bypass _MAXIMUM_RANGE_SIZE.
        with self.assertRaises(ValueError):
            test_mediator._ParseVolumeIdentifiersString("1..6000,6001..12000")

        # Entering "all" in _PromptForVolumeIdentifiers selects only the
        # allowed volume_identifiers subset instead of failing validation.
        input_reader = command_line.FileObjectInputReader(io.BytesIO(b"all\n"))
        output_writer = command_line.FileObjectOutputWriter(io.BytesIO())
        subset_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=input_reader, output_writer=output_writer
        )
        fake_volume_system = types.SimpleNamespace(
            volume_identifiers=["p1", "p2", "p3"]
        )
        selected = subset_mediator._PromptForVolumeIdentifiers(
            fake_volume_system,
            ["p1", "p2"],
            "Select partitions:",
            "Partitions",
            "partition",
            prefix="p",
        )
        self.assertEqual(selected, ["p1", "p2"])

        # _GetSortedVolumes handles Unicode superscript digits and >4300-digit IDs.
        long_identifier = "p" + ("1" * 4301)
        weird_volume_system = types.SimpleNamespace(
            GetVolumeByIdentifier=lambda identifier: types.SimpleNamespace(
                identifier=identifier
            )
        )
        sorted_volumes = list(
            subset_mediator._GetSortedVolumes(
                weird_volume_system, [long_identifier, "p10", "p2", "p²"]
            )
        )
        self.assertEqual(
            [volume.identifier for volume in sorted_volumes],
            ["p²", "p2", "p10", long_identifier],
        )

    def testPrintAPFSVolumeIdentifiersOverview(self):
        """Tests the _PrintAPFSVolumeIdentifiersOverview function."""
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_apfs_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS_CONTAINER,
            location="/",
            parent=test_raw_path_spec,
        )

        volume_system = apfs_volume_system.APFSVolumeSystem()
        volume_system.Open(test_apfs_container_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintAPFSVolumeIdentifiersOverview(volume_system, ["apfs1"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following Apple File System (APFS) volumes were found:",
            b"",
            b"Identifier      Name",
            b"apfs1           apfs_test",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testPrintLVMVolumeIdentifiersOverview(self):
        """Tests the _PrintLVMVolumeIdentifiersOverview function."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_lvm_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=test_raw_path_spec
        )

        volume_system = lvm_volume_system.LVMVolumeSystem()
        volume_system.Open(test_lvm_container_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintLVMVolumeIdentifiersOverview(volume_system, ["lvm1"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following Logical Volume Manager (LVM) volumes were found:",
            b"",
            b"Identifier",
            b"lvm1",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testPrintPartitionIdentifiersOverviewGPT(self):
        """Tests the _PrintPartitionIdentifiersOverview function on GPT back-end."""
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_gpt_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=test_raw_path_spec
        )

        volume_system = gpt_volume_system.GPTVolumeSystem()
        volume_system.Open(test_gpt_container_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintPartitionIdentifiersOverview(volume_system, ["p1", "p2"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following partitions were found:",
            b"",
            b"Identifier      Offset (in bytes)       Size (in bytes)",
            b"p1              1048576 (0x00100000)    64.0KiB / 65.5kB (65536 B)",
            b"p2              2097152 (0x00200000)    64.0KiB / 65.5kB (65536 B)",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testPrintPartitionIdentifiersOverviewGPTNonSequential(self):
        """Tests the _PrintPartitionIdentifiersOverview function on GPT back-end."""
        test_path = self._GetTestFilePath(["gpt_non_sequential.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_gpt_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=test_raw_path_spec
        )

        volume_system = gpt_volume_system.GPTVolumeSystem()
        volume_system.Open(test_gpt_container_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintPartitionIdentifiersOverview(volume_system, ["p1", "p3"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following partitions were found:",
            b"",
            b"Identifier      Offset (in bytes)       Size (in bytes)",
            b"p1              1048576 (0x00100000)    64.0KiB / 65.5kB (65536 B)",
            b"p3              3145728 (0x00300000)    64.0KiB / 65.5kB (65536 B)",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testPrintPartitionIdentifiersOverviewTSK(self):
        """Tests the _PrintPartitionIdentifiersOverview function on TSK back-end."""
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

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintPartitionIdentifiersOverview(volume_system, ["p1", "p5"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following partitions were found:",
            b"",
            b"Identifier      Offset (in bytes)       Size (in bytes)",
            b"p1              512 (0x00000200)        64.5KiB / 66.0kB (66048 B)",
            b"p5              67072 (0x00010600)      64.5KiB / 66.0kB (66048 B)",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testPrintVSSStoreIdentifiersOverview(self):
        """Tests the _PrintVSSStoreIdentifiersOverview function."""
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

        volume_system = vshadow_volume_system.VShadowVolumeSystem()
        volume_system.Open(test_vss_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        test_mediator._PrintVSSStoreIdentifiersOverview(volume_system, ["vss1", "vss2"])

        file_object.seek(0, os.SEEK_SET)
        output_data = file_object.read()

        expected_output_data = [
            b"The following Volume Shadow Snapshots (VSS) were found:",
            b"",
            b"Identifier      Creation Time",
            b"vss1            2021-05-01 17:40:03.2230304",
            b"vss2            2021-05-01 17:41:28.2249863",
            b"",
        ]

        if not win32console:
            # Using join here since Python 3 does not support format of bytes.
            expected_output_data[2] = b"".join(
                [b"\x1b[1m", expected_output_data[2], b"\x1b[0m"]
            )

        self.assertEqual(output_data.split(b"\n"), expected_output_data)

    def testReadSelectedVolumesAPFS(self):
        """Tests the _ReadSelectedVolumes function on APFS back-end."""
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_apfs_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS_CONTAINER,
            location="/",
            parent=test_raw_path_spec,
        )

        volume_system = apfs_volume_system.APFSVolumeSystem()
        volume_system.Open(test_apfs_container_path_spec)

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(
            volume_system, prefix="apfs"
        )
        self.assertEqual(selected_volumes, ["apfs1"])

    def testReadSelectedVolumesGPT(self):
        """Tests the _ReadSelectedVolumes function on GPT back-end.."""
        test_path = self._GetTestFilePath(["gpt.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_gpt_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=test_raw_path_spec
        )

        volume_system = gpt_volume_system.GPTVolumeSystem()
        volume_system.Open(test_gpt_container_path_spec)

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(volume_system, prefix="p")
        self.assertEqual(selected_volumes, ["p1", "p2"])

    def testReadSelectedVolumesGPTNonSequential(self):
        """Tests the _ReadSelectedVolumes function on GPT back-end.."""
        test_path = self._GetTestFilePath(["gpt_non_sequential.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_gpt_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_GPT, location="/", parent=test_raw_path_spec
        )

        volume_system = gpt_volume_system.GPTVolumeSystem()
        volume_system.Open(test_gpt_container_path_spec)

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(volume_system, prefix="p")
        self.assertEqual(selected_volumes, ["p1", "p3"])

    def testReadSelectedVolumesLVM(self):
        """Tests the _ReadSelectedVolumes function on LVM back-end."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_lvm_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=test_raw_path_spec
        )

        volume_system = lvm_volume_system.LVMVolumeSystem()
        volume_system.Open(test_lvm_container_path_spec)

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(
            volume_system, prefix="lvm"
        )
        self.assertEqual(selected_volumes, ["lvm1", "lvm2"])

    def testReadSelectedVolumesTSK(self):
        """Tests the _ReadSelectedVolumes function on TSK back-end.."""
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

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(volume_system, prefix="p")
        self.assertEqual(selected_volumes, ["p1", "p5"])

    def testReadSelectedVolumesVShadow(self):
        """Tests the _ReadSelectedVolumes function on VShadow back-end."""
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

        volume_system = vshadow_volume_system.VShadowVolumeSystem()
        volume_system.Open(test_vss_path_spec)

        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader
        )

        selected_volumes = test_mediator._ReadSelectedVolumes(
            volume_system, prefix="vss"
        )
        self.assertEqual(selected_volumes, ["vss1", "vss2"])

    def testGetAPFSVolumeIdentifiers(self):
        """Tests the GetAPFSVolumeIdentifiers function."""
        test_path = self._GetTestFilePath(["apfs.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_apfs_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_APFS_CONTAINER,
            location="/",
            parent=test_raw_path_spec,
        )

        volume_system = apfs_volume_system.APFSVolumeSystem()
        volume_system.Open(test_apfs_container_path_spec)

        # Test selection of single volume.
        input_file_object = io.BytesIO(b"1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetAPFSVolumeIdentifiers(
            volume_system, ["apfs1"]
        )

        self.assertEqual(volume_identifiers, ["apfs1"])

        # Test selection of single volume.
        input_file_object = io.BytesIO(b"apfs1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetAPFSVolumeIdentifiers(
            volume_system, ["apfs1"]
        )

        self.assertEqual(volume_identifiers, ["apfs1"])

        # Test selection of single volume with invalid input on first attempt.
        input_file_object = io.BytesIO(b"bogus\napfs1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetAPFSVolumeIdentifiers(
            volume_system, ["apfs1"]
        )

        self.assertEqual(volume_identifiers, ["apfs1"])

        # Test selection of all volumes.
        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetAPFSVolumeIdentifiers(
            volume_system, ["apfs1"]
        )

        self.assertEqual(volume_identifiers, ["apfs1"])

        # Test selection of no volumes.
        input_file_object = io.BytesIO(b"\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetAPFSVolumeIdentifiers(
            volume_system, ["apfs1"]
        )

        self.assertEqual(volume_identifiers, [])

    def testGetLVMVolumeIdentifiers(self):
        """Tests the GetLVMVolumeIdentifiers function."""
        test_path = self._GetTestFilePath(["lvm.raw"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        test_raw_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_RAW, parent=test_os_path_spec
        )
        test_lvm_container_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_LVM, location="/", parent=test_raw_path_spec
        )

        volume_system = lvm_volume_system.LVMVolumeSystem()
        volume_system.Open(test_lvm_container_path_spec)

        # Test selection of single volume.
        input_file_object = io.BytesIO(b"1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetLVMVolumeIdentifiers(
            volume_system, ["lvm1"]
        )

        self.assertEqual(volume_identifiers, ["lvm1"])

        # Test selection of single volume.
        input_file_object = io.BytesIO(b"lvm1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetLVMVolumeIdentifiers(
            volume_system, ["lvm1"]
        )

        self.assertEqual(volume_identifiers, ["lvm1"])

        # Test selection of single volume with invalid input on first attempt.
        input_file_object = io.BytesIO(b"bogus\nlvm1\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetLVMVolumeIdentifiers(
            volume_system, ["lvm1"]
        )

        self.assertEqual(volume_identifiers, ["lvm1"])

        # Test selection of all volumes.
        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetLVMVolumeIdentifiers(
            volume_system, ["lvm1", "lvm2"]
        )

        self.assertEqual(volume_identifiers, ["lvm1", "lvm2"])

        # Test selection of no volumes.
        input_file_object = io.BytesIO(b"\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetLVMVolumeIdentifiers(
            volume_system, ["lvm1"]
        )

        self.assertEqual(volume_identifiers, [])

    def testGetPartitionIdentifiers(self):
        """Tests the GetPartitionIdentifiers function."""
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

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        # Test selection of single partition.
        input_file_object = io.BytesIO(b"5\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetPartitionIdentifiers(
            volume_system, ["p1", "p5"]
        )

        self.assertEqual(volume_identifiers, ["p5"])

        # Test selection of single partition.
        input_file_object = io.BytesIO(b"p5\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetPartitionIdentifiers(
            volume_system, ["p1", "p5"]
        )

        self.assertEqual(volume_identifiers, ["p5"])

        # Test selection of single partition with invalid input on first attempt.
        input_file_object = io.BytesIO(b"bogus\np5\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetPartitionIdentifiers(
            volume_system, ["p1", "p5"]
        )

        self.assertEqual(volume_identifiers, ["p5"])

        # Test selection of all partitions.
        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetPartitionIdentifiers(
            volume_system, ["p1", "p5"]
        )

        self.assertEqual(volume_identifiers, ["p1", "p5"])

        # Test selection of no partitions.
        input_file_object = io.BytesIO(b"\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetPartitionIdentifiers(
            volume_system, ["p1", "p5"]
        )

        self.assertEqual(volume_identifiers, [])

    def testGetVSSStoreIdentifiers(self):
        """Tests the GetVSSStoreIdentifiers function."""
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

        volume_system = vshadow_volume_system.VShadowVolumeSystem()
        volume_system.Open(test_vss_path_spec)

        file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=test_output_writer
        )

        # Test selection of single store.
        input_file_object = io.BytesIO(b"2\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetVSSStoreIdentifiers(
            volume_system, ["vss1", "vss2"]
        )

        self.assertEqual(volume_identifiers, ["vss2"])

        # Test selection of single store.
        input_file_object = io.BytesIO(b"vss2\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetVSSStoreIdentifiers(
            volume_system, ["vss1", "vss2"]
        )

        self.assertEqual(volume_identifiers, ["vss2"])

        # Test selection of single store with invalid input on first attempt.
        input_file_object = io.BytesIO(b"bogus\nvss2\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetVSSStoreIdentifiers(
            volume_system, ["vss1", "vss2"]
        )

        self.assertEqual(volume_identifiers, ["vss2"])

        # Test selection of all stores.
        input_file_object = io.BytesIO(b"all\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetVSSStoreIdentifiers(
            volume_system, ["vss1", "vss2"]
        )

        self.assertEqual(volume_identifiers, ["vss1", "vss2"])

        # Test selection of no stores.
        input_file_object = io.BytesIO(b"\n")
        test_input_reader = command_line.FileObjectInputReader(input_file_object)

        output_file_object = io.BytesIO()
        test_output_writer = command_line.FileObjectOutputWriter(output_file_object)

        test_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=test_input_reader, output_writer=test_output_writer
        )

        volume_identifiers = test_mediator.GetVSSStoreIdentifiers(
            volume_system, ["vss1", "vss2"]
        )

        self.assertEqual(volume_identifiers, [])

    def testParseVolumeIdentifiersStringPublicAndPrintWarning(self):
        """Tests ParseVolumeIdentifiersString, PrintWarning, and overview errors."""
        file_object = io.BytesIO()
        output_writer = command_line.FileObjectOutputWriter(file_object)
        test_mediator = command_line.CLIVolumeScannerMediator(
            output_writer=output_writer
        )

        self.assertEqual(
            test_mediator.ParseVolumeIdentifiersString("1,3..5"),
            [1, 3, 4, 5],
        )

        # Inverted or huge ranges are rejected instead of expanding into RAM.
        with self.assertRaises(ValueError):
            test_mediator.ParseVolumeIdentifiersString("5..3")
        with self.assertRaises(ValueError):
            test_mediator.ParseVolumeIdentifiersString("1..999999999")

        # CLITabularTableView handles 0 rows with headers and idempotent Write().
        empty_table = command_line.CLITabularTableView(
            column_names=["Identifier", "Name"]
        )
        table_buffer_1 = io.BytesIO()
        empty_table.Write(command_line.FileObjectOutputWriter(table_buffer_1))
        table_buffer_2 = io.BytesIO()
        empty_table.Write(command_line.FileObjectOutputWriter(table_buffer_2))
        self.assertEqual(table_buffer_1.getvalue(), table_buffer_2.getvalue())

        # _FormatHumanReadableSize handles petabytes and values beyond yottabytes.
        self.assertIn("PB", test_mediator._FormatHumanReadableSize(2 * 1000**5))
        self.assertTrue(test_mediator._FormatHumanReadableSize(1000**10).endswith(" B"))

        test_mediator.PrintWarning("something happened")
        file_object.seek(0, os.SEEK_SET)
        self.assertIn(b"[WARNING] something happened", file_object.read())

        # Missing volume in overview methods raises ScannerError.
        empty_volume_system = types.SimpleNamespace(
            GetVolumeByIdentifier=lambda _identifier: None
        )
        for method in (
            test_mediator._PrintAPFSVolumeIdentifiersOverview,
            test_mediator._PrintLVMVolumeIdentifiersOverview,
            test_mediator._PrintPartitionIdentifiersOverview,
            test_mediator._PrintVSSStoreIdentifiersOverview,
        ):
            with self.assertRaises(errors.ScannerError):
                method(empty_volume_system, ["v1"])

        # VSS overview with HasExternalData() == True.
        vss_volume = types.SimpleNamespace(
            identifier="vss1",
            GetAttribute=lambda _name: types.SimpleNamespace(value=130000000000000000),
            HasExternalData=lambda: True,
        )
        vss_volume_system = types.SimpleNamespace(
            GetVolumeByIdentifier=lambda _identifier: vss_volume
        )
        file_object.seek(0, os.SEEK_SET)
        file_object.truncate(0)
        test_mediator._PrintVSSStoreIdentifiersOverview(vss_volume_system, ["vss1"])
        file_object.seek(0, os.SEEK_SET)
        self.assertIn(b"WARNING: data stored outside volume", file_object.read())

    def testUnlockEncryptedVolume(self):
        """Tests the UnlockEncryptedVolume function."""
        credentials = types.SimpleNamespace(CREDENTIALS=["key", "password"])

        # Test all encrypted volume type indicators with skip (by name and index).
        for type_indicator, expected_text in (
            (definitions.TYPE_INDICATOR_APFS_CONTAINER, b"APFS encrypted volume"),
            (definitions.TYPE_INDICATOR_BDE, b"BitLocker encrypted volume"),
            (
                definitions.TYPE_INDICATOR_CS,
                b"CoreStorage (FileVault) encrypted volume",
            ),
            (definitions.TYPE_INDICATOR_LUKSDE, b"LUKS encrypted volume"),
            ("OTHER", b"Found an encrypted volume"),
        ):
            locked_node = types.SimpleNamespace(
                type_indicator=type_indicator, path_spec="fake_spec"
            )
            input_reader = command_line.FileObjectInputReader(io.BytesIO(b"skip\n"))
            output_buffer = io.BytesIO()
            output_writer = command_line.FileObjectOutputWriter(output_buffer)
            mediator = command_line.CLIVolumeScannerMediator(
                input_reader=input_reader, output_writer=output_writer
            )
            scanner = types.SimpleNamespace()

            result = mediator.UnlockEncryptedVolume(
                scanner, None, locked_node, credentials
            )
            self.assertFalse(result)
            output_buffer.seek(0, os.SEEK_SET)
            self.assertIn(expected_text, output_buffer.read())

        # Test invalid credential, invalid hex key (TypeError), BackEndError,
        # failed unlock, and successful unlock by numeric index.
        locked_node = types.SimpleNamespace(
            type_indicator=definitions.TYPE_INDICATOR_BDE, path_spec="fake_spec"
        )
        # Inputs:
        # 1) "99" -> unsupported credential
        # 2) "key" -> getpass returns non-str -> codecs.decode raises TypeError
        # 3) "1" (key) -> getpass returns "0102" -> Unlock raises BackEndError
        # 4) "2" (password) -> getpass returns "wrong" -> Unlock returns False
        # 5) "password" -> getpass returns "secret" -> Unlock returns True
        input_reader = command_line.FileObjectInputReader(
            io.BytesIO(b"99\nkey\n1\n2\npassword\n")
        )
        output_buffer = io.BytesIO()
        output_writer = command_line.FileObjectOutputWriter(output_buffer)
        mediator = command_line.CLIVolumeScannerMediator(
            input_reader=input_reader, output_writer=output_writer
        )

        unlock_results = iter([errors.BackEndError("backend failure"), False, True])
        unlock_calls = []

        def _Unlock(scan_context, path_spec, credential_type, credential_data):
            """Simulates unlocking an encrypted volume."""
            unlock_calls.append(
                (scan_context, path_spec, credential_type, credential_data)
            )
            unlock_result = next(unlock_results)
            if isinstance(unlock_result, Exception):
                raise unlock_result
            return unlock_result

        scanner = types.SimpleNamespace(Unlock=_Unlock)

        getpass_values = iter([12345, "0102", "wrong", "secret"])
        original_getpass = getpass.getpass
        getpass.getpass = lambda _prompt="": next(getpass_values)
        try:
            result = mediator.UnlockEncryptedVolume(
                scanner, "ctx", locked_node, credentials
            )
        finally:
            getpass.getpass = original_getpass

        self.assertTrue(result)
        self.assertEqual(len(unlock_calls), 3)
        output_buffer.seek(0, os.SEEK_SET)
        output = output_buffer.read()
        self.assertIn(b"Unsupported credential: 99", output)
        self.assertIn(b"Unsupported credential data.", output)
        self.assertIn(b"Unable to unlock volume.", output)

        # CLITabularTableView handles shorter column_sizes and empty rows.
        table_view = command_line.CLITabularTableView(
            column_names=["A", "B", "C"], column_sizes=[4]
        )
        table_view.AddRow(["1", "2", "3"])
        table_buffer = io.BytesIO()
        table_writer = command_line.FileObjectOutputWriter(table_buffer)
        table_view.Write(table_writer)
        table_view._WriteRow(table_writer, [], [])

        # _ParseVolumeIdentifiersString trims whitespace around tokens and ranges
        # and sorts prefixed identifiers numerically (not lexicographically).
        self.assertEqual(
            mediator._ParseVolumeIdentifiersString(" p1 , p3 .. p4 ", prefix="p"),
            ["p1", "p3", "p4"],
        )
        self.assertEqual(
            mediator._ParseVolumeIdentifiersString("1..12", prefix="vss"),
            [f"vss{index:d}" for index in range(1, 13)],
        )

        # _PromptForVolumeIdentifiers flushes output before blocking on Read.
        events = []

        class _TrackingOutputWriter:
            """Output writer recording write and flush calls."""

            def Write(self, string):
                """Records a write."""
                events.append(("write", string))

            def Flush(self):
                """Records a flush."""
                events.append(("flush", None))

        class _TrackingInputReader:
            """Input reader recording read calls."""

            def Read(self):
                """Records a read and returns selection."""
                events.append(("read", None))
                return "vss1\n"

        flush_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=_TrackingInputReader(),
            output_writer=_TrackingOutputWriter(),
        )
        fake_volume_system = types.SimpleNamespace(volume_identifiers=["vss1", "vss2"])
        selected = flush_mediator._PromptForVolumeIdentifiers(
            fake_volume_system,
            ["vss1", "vss2"],
            "Select snapshots",
            "Snapshots",
            "snapshots",
            "vss",
        )
        self.assertEqual(selected, ["vss1"])
        flush_index = events.index(("flush", None))
        read_index = events.index(("read", None))
        self.assertLess(flush_index, read_index)

        # _SanitizeTerminalString strips ANSI escape sequences and control chars.
        self.assertEqual(
            mediator._SanitizeTerminalString("Vol\x1b[31mName\r\n\x7f"),
            "Vol[31mName",
        )

        # EOFError from getpass.getpass exits UnlockEncryptedVolume cleanly.
        eof_reader = command_line.FileObjectInputReader(io.BytesIO(b"password\n"))
        eof_output = io.BytesIO()
        eof_mediator = command_line.CLIVolumeScannerMediator(
            input_reader=eof_reader,
            output_writer=command_line.FileObjectOutputWriter(eof_output),
        )

        def _RaiseEOF(_prompt=""):
            """Raises EOFError."""
            raise EOFError("stdin closed")

        original_getpass = getpass.getpass
        getpass.getpass = _RaiseEOF
        try:
            self.assertFalse(
                eof_mediator.UnlockEncryptedVolume(
                    scanner, "ctx", locked_node, credentials
                )
            )
        finally:
            getpass.getpass = original_getpass


if __name__ == "__main__":
    unittest.main()
