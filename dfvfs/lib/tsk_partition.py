"""Helper functions for SleuthKit (TSK) partition support."""

import pytsk3


def TSKVsPartIsDOSLogical(tsk_vs_part):
    """Determines if the TSK volume system part is a DOS logical partition.

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.

    Returns:
      bool: True if the part belongs to a DOS extended boot record table.
    """
    tsk_vs_info = getattr(tsk_vs_part, "vs", None)
    if getattr(tsk_vs_info, "vstype", None) != pytsk3.TSK_VS_TYPE_DOS:
        return False

    tsk_slot_num = getattr(tsk_vs_part, "slot_num", -1)
    tsk_table_num = getattr(tsk_vs_part, "table_num", -1)
    return tsk_slot_num >= 0 and tsk_table_num >= 1


def TSKVsPartGetPartitionIndex(tsk_vs_part, allocated_index, logical_index=None):
    """Determines the 0-based partition index for an allocated TSK part.

    For DOS partition tables primary partitions use their slot number (0..3)
    and extended logical partitions are numbered sequentially starting at
    index 4 (for example '/p5', '/p6').

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.
      allocated_index (int): 0-based sequential index among allocated parts.
      logical_index (Optional[int]): 0-based sequential discovery index among
          allocated DOS logical partitions.

    Returns:
      int: 0-based partition index.
    """
    tsk_vs_info = getattr(tsk_vs_part, "vs", None)
    if getattr(tsk_vs_info, "vstype", None) == pytsk3.TSK_VS_TYPE_DOS:
        tsk_slot_num = getattr(tsk_vs_part, "slot_num", -1)
        tsk_table_num = getattr(tsk_vs_part, "table_num", -1)
        if tsk_slot_num >= 0 and tsk_table_num >= 0:
            if tsk_table_num == 0:
                return tsk_slot_num
            if logical_index is not None:
                return 4 + logical_index
            return 3 + tsk_table_num

    return allocated_index


def TSKVolumeGetPartitionIndex(tsk_volume, target_part, allocated_index):
    """Determines the 0-based partition index for a part within a TSK volume.

    Args:
      tsk_volume (pytsk3.Volume_Info): TSK volume information.
      target_part (pytsk3.TSK_VS_PART_INFO): target allocated TSK part.
      allocated_index (int): 0-based sequential index among allocated parts.

    Returns:
      int: 0-based partition index.
    """
    if TSKVsPartIsDOSLogical(target_part):
        target_addr = getattr(target_part, "addr", None)
        logical_index = 0
        for tsk_vs_part in list(tsk_volume):
            if not TSKVsPartIsAllocated(tsk_vs_part):
                continue
            if not TSKVsPartIsDOSLogical(tsk_vs_part):
                continue
            part_addr = getattr(tsk_vs_part, "addr", None)
            if tsk_vs_part is target_part or (
                target_addr is not None and part_addr == target_addr
            ):
                return 4 + logical_index
            logical_index += 1

    return TSKVsPartGetPartitionIndex(target_part, allocated_index)


def TSKPartitionLocationGetIndex(location):
    """Parses a '/p<N>' TSK partition location into a 0-based partition index.

    Args:
      location (str): path specification location.

    Returns:
      int: 0-based partition index or None if location is not a valid '/p<N>'
          partition location.
    """
    if (
        isinstance(location, str)
        and location.startswith("/p")
        and len(location) > 2
        and location[2:].isascii()
        and location[2:].isdigit()
    ):
        try:
            partition_index = int(location[2:], 10) - 1
        except ValueError:
            return None
        if partition_index >= 0:
            return partition_index

    return None


def GetTSKVsPartByPathSpec(tsk_volume, path_spec):
    """Retrieves the TSK volume system part object from the TSK volume object.

    Args:
      tsk_volume (pytsk3.Volume_Info): TSK volume information.
      path_spec (PathSpec): path specification.

    Returns:
      tuple: containing:

        pytsk3.TSK_VS_PART_INFO: TSK volume system part information or
            None on error.
        int: partition index or None if not available.
    """
    location = getattr(path_spec, "location", None)
    part_index = getattr(path_spec, "part_index", None)
    sector_size = getattr(path_spec, "sector_size", None)
    start_offset = getattr(path_spec, "start_offset", None)
    requested_partition_index = None

    if part_index is None:
        requested_partition_index = TSKPartitionLocationGetIndex(location)

        if requested_partition_index is None and start_offset is None:
            return None, None

    bytes_per_sector = sector_size or TSKVolumeGetBytesPerSector(tsk_volume)

    # pytsk3 does not handle the Volume_Info iterator correctly therefore
    # the explicit cast to list is needed to prevent the iterator terminating
    # too soon or looping forever.
    tsk_vs_part_list = list(tsk_volume)
    number_of_tsk_vs_parts = len(tsk_vs_part_list)
    if number_of_tsk_vs_parts == 0:
        return None, None

    if part_index is not None:
        if (
            isinstance(part_index, bool)
            or not isinstance(part_index, int)
            or part_index < 0
            or part_index >= number_of_tsk_vs_parts
        ):
            return None, None

        allocated_index = 0
        for current_part_index, tsk_vs_part in enumerate(tsk_vs_part_list):
            is_allocated = TSKVsPartIsAllocated(tsk_vs_part)
            if current_part_index == part_index:
                if not is_allocated:
                    return tsk_vs_part, None
                return tsk_vs_part, allocated_index
            if is_allocated:
                allocated_index += 1

        return None, None

    if requested_partition_index is not None:
        allocated_index = 0
        logical_index = 0
        sequential_match = None
        for tsk_vs_part in tsk_vs_part_list:
            if not TSKVsPartIsAllocated(tsk_vs_part):
                continue

            part_partition_index = TSKVsPartGetPartitionIndex(
                tsk_vs_part, allocated_index, logical_index=logical_index
            )
            if part_partition_index == requested_partition_index:
                return tsk_vs_part, allocated_index

            # Keep sequential 1-based allocated partition lookup as a fallback
            # for callers addressing extended DOS partitions sequentially
            # (for example '/p2' on an MBR disk with '/p1' and '/p5').
            if (
                TSKVsPartIsDOSLogical(tsk_vs_part)
                and allocated_index == requested_partition_index
            ):
                sequential_match = (tsk_vs_part, allocated_index)

            if TSKVsPartIsDOSLogical(tsk_vs_part):
                logical_index += 1

            allocated_index += 1

        if sequential_match is not None:
            return sequential_match

        return None, None

    if (
        start_offset is None
        or isinstance(start_offset, bool)
        or not isinstance(start_offset, int)
        or start_offset < 0
    ):
        return None, None

    allocated_index = 0
    unallocated_match = None
    for tsk_vs_part in tsk_vs_part_list:
        is_allocated = TSKVsPartIsAllocated(tsk_vs_part)
        start_sector = TSKVsPartGetStartSector(tsk_vs_part)

        if start_sector is not None and start_sector * bytes_per_sector == start_offset:
            if is_allocated:
                return tsk_vs_part, allocated_index
            if unallocated_match is None:
                unallocated_match = tsk_vs_part

        if is_allocated:
            allocated_index += 1

    if unallocated_match is not None:
        return unallocated_match, None

    return None, None


def TSKVolumeGetBytesPerSector(tsk_volume):
    """Retrieves the number of bytes per sector from a TSK volume object.

    Args:
      tsk_volume (pytsk3.Volume_Info): TSK volume information.

    Returns:
      int: number of bytes per sector or 512 by default.
    """
    # Note that because pytsk3.Volume_Info does not explicitly defines info we need to
    # check if the attribute exists and has a value other than None. Default to 512
    # otherwise.
    tsk_volume_info = getattr(tsk_volume, "info", None)
    if tsk_volume_info is None:
        return 512

    block_size = getattr(tsk_volume_info, "block_size", None)
    return block_size or 512


def TSKVolumeInfoHasScannablePartitions(tsk_volume):
    """Determines if the TSK volume information has scannable partitions.

    A TSK volume information is considered to have scannable partitions
    when it contains at least one allocated part and no allocated part
    starts at offset zero, that is at the location of the partition table
    itself. Since scanning such a part detects the same partition table
    again and results in an endless loop of scan nodes, for example the
    whole disk partition of a BSD disklabel.

    Args:
      tsk_volume (pytsk3.Volume_Info): TSK volume information.

    Returns:
      bool: True if the volume information contains at least one allocated
          partition that does not start at the location of the partition
          table, False otherwise.
    """
    has_scannable_partitions = False

    # Note that because pytsk3 does not handle the Volume_Info iterator correctly the
    # explicit cast to list is needed to prevent the iterator terminating too soon or
    # looping forever.
    for tsk_vs_part in list(tsk_volume):
        if not TSKVsPartIsAllocated(tsk_vs_part):
            continue

        if TSKVsPartGetStartSector(tsk_vs_part) == 0:
            return False

        has_scannable_partitions = True

    return has_scannable_partitions


def TSKVsPartGetNumberOfSectors(tsk_vs_part):
    """Retrieves the number of sectors of a TSK volume system part object.

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.

    Returns:
      int: number of sectors or None.
    """
    # Note that because pytsk3.TSK_VS_PART_INFO does not explicitly defines len we need
    # to check if the attribute exists.
    return getattr(tsk_vs_part, "len", None)


def TSKVsPartGetStartSector(tsk_vs_part):
    """Retrieves the start sector of a TSK volume system part object.

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.

    Returns:
      int: start sector or None.
    """
    # Note that because pytsk3.TSK_VS_PART_INFO does not explicitly defines start we
    # need to check if the attribute exists.
    return getattr(tsk_vs_part, "start", None)


def TSKVsPartIsAllocated(tsk_vs_part):
    """Determines if the TSK volume system part object is allocated.

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.

    Returns:
      bool: True if the volume system part is allocated, False otherwise.
    """
    # Note that because pytsk3.TSK_VS_PART_INFO does not explicitly defines flags need
    # to check if the attribute exists.
    # The flags are an instance of TSK_VS_PART_FLAG_ENUM.
    tsk_vs_part_flags = getattr(tsk_vs_part, "flags", None)

    is_allocated = (
        tsk_vs_part_flags is not None
        and tsk_vs_part_flags == pytsk3.TSK_VS_PART_FLAG_ALLOC
    )
    tsk_vs = getattr(tsk_vs_part, "vs", None)
    tsk_vs_vstype = getattr(tsk_vs, "vstype", pytsk3.TSK_VS_TYPE_UNSUPP)

    # For BSD disklabel consider c and d partitions (slot 2 and 3) as metadata part of
    # the disklabel volume itself and not a partition of the volume.
    if tsk_vs_vstype == pytsk3.TSK_VS_TYPE_BSD:
        tsk_vs_part_slot_num = getattr(tsk_vs_part, "slot_num", None)
        if tsk_vs_part_slot_num in (None, 2, 3):
            is_allocated = False

    # For APM partition tables the description needs to be checked to determine the
    # usage of the part.
    elif tsk_vs_vstype == pytsk3.TSK_VS_TYPE_MAC:
        tsk_vs_part_desc = getattr(tsk_vs_part, "desc", None)

        return is_allocated and tsk_vs_part_desc not in (
            b"Apple_partition_map",
            b"Apple_Free",
        )

    return is_allocated


def TSKVsPartIsMetadata(tsk_vs_part):
    """Determines if the TSK volume system part object is metadata.

    Args:
      tsk_vs_part (pytsk3.TSK_VS_PART_INFO): TSK volume system part information.

    Returns:
      bool: True if the volume system part is metadata, False otherwise.
    """
    tsk_vs_part_flags = getattr(tsk_vs_part, "flags", None)
    if tsk_vs_part_flags is not None and (
        tsk_vs_part_flags & pytsk3.TSK_VS_PART_FLAG_META
    ):
        return True

    tsk_vs = getattr(tsk_vs_part, "vs", None)
    tsk_vs_vstype = getattr(tsk_vs, "vstype", pytsk3.TSK_VS_TYPE_UNSUPP)
    if tsk_vs_vstype == pytsk3.TSK_VS_TYPE_MAC:
        return getattr(tsk_vs_part, "desc", None) == b"Apple_partition_map"

    return False
