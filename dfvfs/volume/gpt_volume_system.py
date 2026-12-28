"""The GUID Partition Table (GPT) volume system."""

from dfvfs.lib import definitions
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class GPTVolume(volume_system.FileEntryVolume):
    """Volume that uses pyvsgpt."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        vsgpt_partition = self._file_entry.GetGPTPartition()

        volume_attribute = volume_system.VolumeAttribute(
            "identifier", vsgpt_partition.identifier
        )
        self._AddAttribute(volume_attribute)

        volume_extent = volume_system.VolumeExtent(
            vsgpt_partition.volume_offset, vsgpt_partition.size
        )
        self._extents.append(volume_extent)


class GPTVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pyvsgpt."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_GPT

    VOLUME_IDENTIFIER_PREFIX = "p"

    _VOLUME_CLASS = GPTVolume


factory.Factory.RegisterVolumeSystem(GPTVolumeSystem)
