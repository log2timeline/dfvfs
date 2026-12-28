"""The Apple Partition Map (APM) volume system."""

from dfvfs.lib import definitions
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class APMVolume(volume_system.FileEntryVolume):
    """Volume that uses pyvsapm."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        vsapm_partition = self._file_entry.GetAPMPartition()

        volume_attribute = volume_system.VolumeAttribute(
            "name", vsapm_partition.name_string
        )
        self._AddAttribute(volume_attribute)

        volume_extent = volume_system.VolumeExtent(
            vsapm_partition.volume_offset, vsapm_partition.size
        )
        self._extents.append(volume_extent)


class APMVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pyvsapm."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_APM

    VOLUME_IDENTIFIER_PREFIX = "p"

    _VOLUME_CLASS = APMVolume


factory.Factory.RegisterVolumeSystem(APMVolumeSystem)
