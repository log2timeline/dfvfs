#!/usr/bin/env python3
"""Tests for the SleuthKit (TSK) partition helper functions."""

import types
import unittest

import pytsk3

from dfvfs.lib import definitions
from dfvfs.lib import tsk_partition
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import fake_path_spec
from dfvfs.path import tsk_partition_path_spec
from dfvfs.resolver import context
from dfvfs.vfs import tsk_partition_directory
from dfvfs.vfs import tsk_partition_file_system

from tests import test_lib as shared_test_lib


class TSKPartitionHelperTest(shared_test_lib.BaseTestCase):
    """Tests for the TSK partition helper functions."""

    def testGetTSKVsPartAndHelpers(self):
        """Tests GetTSKVsPartByPathSpec, TSKVolumeGetBytesPerSector, and scannable
        check."""
        # Invalid location (/pabc) returns (None, None).
        test_path_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location="/pabc", parent=fake_path_spec.FakePathSpec(location="/")
        )
        self.assertEqual(
            tsk_partition.GetTSKVsPartByPathSpec([], test_path_spec),
            (None, None),
        )

        # Volume without info attribute or falsy block_size defaults to 512.
        self.assertEqual(tsk_partition.TSKVolumeGetBytesPerSector(object()), 512)
        self.assertEqual(
            tsk_partition.TSKVolumeGetBytesPerSector(
                types.SimpleNamespace(info=types.SimpleNamespace(block_size=0))
            ),
            512,
        )
        self.assertEqual(
            tsk_partition.TSKVolumeGetBytesPerSector(
                types.SimpleNamespace(info=types.SimpleNamespace(block_size=None))
            ),
            512,
        )

        # Matching by location, part_index, and start_offset all return 0-based
        # partition indices consistently.
        dos_vs = types.SimpleNamespace(vstype=pytsk3.TSK_VS_TYPE_DOS)
        parts = [
            types.SimpleNamespace(
                flags=pytsk3.TSK_VS_PART_FLAG_META, start=0, len=1, vs=dos_vs
            ),
            types.SimpleNamespace(
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC, start=1, len=100, vs=dos_vs
            ),
            types.SimpleNamespace(
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC, start=101, len=200, vs=dos_vs
            ),
        ]
        parent = fake_path_spec.FakePathSpec(location="/mbr.raw")
        part_by_loc, idx_by_loc = tsk_partition.GetTSKVsPartByPathSpec(
            parts,
            tsk_partition_path_spec.TSKPartitionPathSpec(location="/p1", parent=parent),
        )
        part_by_idx, idx_by_idx = tsk_partition.GetTSKVsPartByPathSpec(
            parts,
            tsk_partition_path_spec.TSKPartitionPathSpec(part_index=1, parent=parent),
        )
        part_by_off, idx_by_off = tsk_partition.GetTSKVsPartByPathSpec(
            parts,
            tsk_partition_path_spec.TSKPartitionPathSpec(
                start_offset=512, parent=parent
            ),
        )
        self.assertIs(part_by_loc, parts[1])
        self.assertIs(part_by_idx, parts[1])
        self.assertIs(part_by_off, parts[1])
        self.assertEqual(idx_by_loc, 0)
        self.assertEqual(idx_by_idx, 0)
        self.assertEqual(idx_by_off, 0)

        # TSKVolumeInfoHasScannablePartitions returns False when allocated part
        # starts at offset 0.
        partition_at_zero = types.SimpleNamespace(
            flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
            start=0,
            vs=types.SimpleNamespace(vstype=pytsk3.TSK_VS_TYPE_DOS),
        )
        self.assertFalse(
            tsk_partition.TSKVolumeInfoHasScannablePartitions([partition_at_zero])
        )

        # Loose integer locations are rejected and conflicting specifiers do not
        # OR-match META part 0.
        for bad_location in ("/p+1", "/p 1", "/p1_0", "/p0"):
            self.assertEqual(
                tsk_partition.GetTSKVsPartByPathSpec(
                    parts,
                    tsk_partition_path_spec.TSKPartitionPathSpec(
                        location=bad_location, parent=parent
                    ),
                ),
                (None, None),
            )

        # Boolean and non-integer part_index / start_offset are rejected cleanly.
        for bad_kwargs in (
            {"part_index": True},
            {"part_index": "1"},
            {"start_offset": False},
            {"start_offset": "512"},
            {"start_offset": -512},
        ):
            bad_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
                parent=parent, **bad_kwargs
            )
            self.assertEqual(
                tsk_partition.GetTSKVsPartByPathSpec(parts, bad_spec),
                (None, None),
            )

        conflict_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location="/p9", start_offset=0, parent=parent
        )
        self.assertEqual(
            tsk_partition.GetTSKVsPartByPathSpec(parts, conflict_spec),
            (None, None),
        )

        # DOS extended logical partitions map sequentially without colliding
        # when EBR entries occupy non-zero slots (for example table 1 slot 1
        # followed by table 2 slot 0).
        dos_vs = types.SimpleNamespace(vstype=pytsk3.TSK_VS_TYPE_DOS)
        for table_num, slot_num, expected_index in (
            (0, 0, 0),
            (0, 2, 2),
            (1, 0, 4),
            (1, 1, 4),
            (2, 0, 5),
            (3, 0, 6),
        ):
            fake_part = types.SimpleNamespace(
                slot_num=slot_num, table_num=table_num, vs=dos_vs
            )
            self.assertEqual(
                tsk_partition.TSKVsPartGetPartitionIndex(fake_part, 0), expected_index
            )

        ebr_parts = [
            types.SimpleNamespace(
                addr=0,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=0,
                start=2,
                table_num=0,
                vs=dos_vs,
            ),
            types.SimpleNamespace(
                addr=1,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=1,
                start=200,
                table_num=1,
                vs=dos_vs,
            ),
            types.SimpleNamespace(
                addr=2,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=0,
                start=400,
                table_num=2,
                vs=dos_vs,
            ),
            types.SimpleNamespace(
                addr=3,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=1,
                start=600,
                table_num=2,
                vs=dos_vs,
            ),
        ]
        fake_fs = types.SimpleNamespace(
            LOCATION_ROOT="/",
            GetTSKVolume=lambda: ebr_parts,
        )
        root_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location="/", parent=parent
        )
        directory = tsk_partition_directory.TSKPartitionDirectory(fake_fs, root_spec)
        directory_locations = [spec.location for spec in directory.entries]
        self.assertEqual(directory_locations, ["/p1", "/p5", "/p6", "/p7"])

        for expected_location, expected_part in (
            ("/p5", ebr_parts[1]),
            ("/p6", ebr_parts[2]),
            ("/p7", ebr_parts[3]),
        ):
            matched_part, matched_idx = tsk_partition.GetTSKVsPartByPathSpec(
                ebr_parts,
                tsk_partition_path_spec.TSKPartitionPathSpec(
                    location=expected_location, parent=parent
                ),
            )
            self.assertIs(matched_part, expected_part)
            self.assertEqual(
                tsk_partition.TSKVolumeGetPartitionIndex(
                    ebr_parts, matched_part, matched_idx
                )
                + 1,
                int(expected_location[2:], 10),
            )

        # Non-existent primary slot (/p2 when only slots 0 and 2 exist) returns
        # (None, None) instead of falling back to /p3; sequential /p2 lookup
        # still works for a DOS extended logical partition (/p5).
        gapped_primary_parts = [
            types.SimpleNamespace(
                addr=0,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=0,
                start=2,
                table_num=0,
                vs=dos_vs,
            ),
            types.SimpleNamespace(
                addr=1,
                flags=pytsk3.TSK_VS_PART_FLAG_ALLOC,
                len=100,
                slot_num=2,
                start=200,
                table_num=0,
                vs=dos_vs,
            ),
        ]
        self.assertEqual(
            tsk_partition.GetTSKVsPartByPathSpec(
                gapped_primary_parts,
                tsk_partition_path_spec.TSKPartitionPathSpec(
                    location="/p2", parent=parent
                ),
            ),
            (None, None),
        )
        matched_logical, _ = tsk_partition.GetTSKVsPartByPathSpec(
            ebr_parts,
            tsk_partition_path_spec.TSKPartitionPathSpec(location="/p2", parent=parent),
        )
        self.assertIs(matched_logical, ebr_parts[1])

        # >4300-digit location suffix returns None instead of raising ValueError.
        self.assertIsNone(
            tsk_partition.TSKPartitionLocationGetIndex("/p" + ("1" * 4301))
        )

        # Real mbr.raw /p5 extended logical partition resolves by location.
        mbr_path = self._GetTestFilePath(["mbr.raw"])
        self._SkipIfPathNotExists(mbr_path)
        resolver_context = context.Context()
        os_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=mbr_path
        )
        mbr_root_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location="/", parent=os_spec
        )
        mbr_fs = tsk_partition_file_system.TSKPartitionFileSystem(
            resolver_context, mbr_root_spec
        )
        mbr_fs.Open()
        try:
            p5_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
                location="/p5", parent=os_spec
            )
            p5_part, p5_idx = tsk_partition.GetTSKVsPartByPathSpec(
                mbr_fs.GetTSKVolume(), p5_spec
            )
            self.assertIsNotNone(p5_part)
            self.assertEqual(p5_idx, 1)

            missing_p9_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
                location="/p9", parent=os_spec
            )
            self.assertEqual(
                tsk_partition.GetTSKVsPartByPathSpec(
                    mbr_fs.GetTSKVolume(), missing_p9_spec
                ),
                (None, None),
            )
        finally:
            resolver_context.Empty()


if __name__ == "__main__":
    unittest.main()
