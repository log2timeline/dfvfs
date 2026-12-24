"""The Core Storage (CS) volume system."""

from dfvfs.lib import definitions
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class CSVolume(volume_system.FileEntryVolume):
    """Volume that uses pyfvde."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        fvde_logical_volume = self._file_entry.GetFVDELogicalVolume()

        volume_attribute = volume_system.VolumeAttribute(
            "identifier", fvde_logical_volume.identifier
        )
        self._AddAttribute(volume_attribute)

        # TODO: implement in pyfvde
        # TODO: add support for creation time
        # TODO: add support for logical volume extents
        volume_extent = volume_system.VolumeExtent(0, fvde_logical_volume.size)
        self._extents.append(volume_extent)


class CSVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pyfvde."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_CS

    VOLUME_IDENTIFIER_PREFIX = "cs"

    _VOLUME_CLASS = CSVolume


factory.Factory.RegisterVolumeSystem(CSVolumeSystem)
