"""The SleuthKit (TSK) volume system."""

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import tsk_partition
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class TSKVolume(volume_system.Volume):
    """Volume that uses pytsk3."""

    def __init__(self, file_entry, bytes_per_sector):
        """Initializes a volume.

        Args:
          file_entry (TSKPartitionFileEntry): a TSK partition file entry.
          bytes_per_sector (int): number of bytes per sector.
        """
        super().__init__(file_entry.name)
        self._bytes_per_sector = bytes_per_sector
        self._file_entry = file_entry

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        tsk_vs_part = self._file_entry.GetTSKVsPart()

        tsk_addr = getattr(tsk_vs_part, "addr", None)
        if tsk_addr is not None:
            volume_attribute = volume_system.VolumeAttribute("address", tsk_addr)
            self._AddAttribute(volume_attribute)

        tsk_desc = getattr(tsk_vs_part, "desc", None)
        if tsk_desc is not None:
            # pytsk3 returns an UTF-8 encoded byte string.
            try:
                tsk_desc = tsk_desc.decode("utf8")
                volume_attribute = volume_system.VolumeAttribute(
                    "description", tsk_desc
                )
                self._AddAttribute(volume_attribute)
            except UnicodeError:
                pass

        start_sector = tsk_partition.TSKVsPartGetStartSector(tsk_vs_part)
        number_of_sectors = tsk_partition.TSKVsPartGetNumberOfSectors(tsk_vs_part)
        if start_sector is not None and number_of_sectors is not None:
            volume_extent = volume_system.VolumeExtent(
                start_sector * self._bytes_per_sector,
                number_of_sectors * self._bytes_per_sector,
            )
            self._extents.append(volume_extent)


class TSKVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pytsk3."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TSK_PARTITION

    VOLUME_IDENTIFIER_PREFIX = "p"

    def __init__(self):
        """Initializes a volume system.

        Raises:
          VolumeSystemError: if the volume system could not be accessed.
        """
        super().__init__()
        self._bytes_per_sector = 512

    @property
    def bytes_per_sector(self):
        """int: number of bytes per sector."""
        if self._file_system is not None:
            self._EnsureParsed()
        return self._bytes_per_sector

    def _Parse(self):
        """Extracts sections and volumes from the volume system.

        Raises:
          VolumeSystemError: if the volume system has not been opened.
        """
        if self._file_system is None:
            raise errors.VolumeSystemError("Volume system not opened.")

        root_file_entry = self._file_system.GetRootFileEntry()
        tsk_volume = self._file_system.GetTSKVolume()
        # pylint: disable=protected-access
        sector_size = getattr(self._file_system._path_spec, "sector_size", None)
        self._bytes_per_sector = sector_size or (
            tsk_partition.TSKVolumeGetBytesPerSector(tsk_volume)
        )

        if not root_file_entry:
            return

        for sub_file_entry in root_file_entry.sub_file_entries:
            tsk_vs_part = sub_file_entry.GetTSKVsPart()
            start_sector = tsk_partition.TSKVsPartGetStartSector(tsk_vs_part)
            number_of_sectors = tsk_partition.TSKVsPartGetNumberOfSectors(tsk_vs_part)

            if start_sector is None or number_of_sectors is None:
                continue

            if tsk_partition.TSKVsPartIsAllocated(tsk_vs_part):
                volume = TSKVolume(sub_file_entry, self._bytes_per_sector)
                self._AddVolume(volume)

            if tsk_partition.TSKVsPartIsMetadata(tsk_vs_part):
                extent_type = volume_system.VolumeExtent.EXTENT_TYPE_METADATA
            else:
                extent_type = volume_system.VolumeExtent.EXTENT_TYPE_DATA

            volume_extent = volume_system.VolumeExtent(
                start_sector * self._bytes_per_sector,
                number_of_sectors * self._bytes_per_sector,
                extent_type=extent_type,
            )

            self._sections.append(volume_extent)


factory.Factory.RegisterVolumeSystem(TSKVolumeSystem)
