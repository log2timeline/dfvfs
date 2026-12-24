"""The Logical Volume Manager (LVM) volume system."""

from dfvfs.lib import definitions
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class LVMVolume(volume_system.FileEntryVolume):
    """Volume that uses pyvslvm."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        vslvm_logical_volume = self._file_entry.GetLVMLogicalVolume()

        volume_attribute = volume_system.VolumeAttribute(
            "identifier", vslvm_logical_volume.identifier
        )
        self._AddAttribute(volume_attribute)

        # TODO: implement in pyvslvm
        # TODO: add support for creation time
        # TODO: add support for logical volume extents
        volume_extent = volume_system.VolumeExtent(0, vslvm_logical_volume.size)
        self._extents.append(volume_extent)


class LVMVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pyvslvm."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_LVM

    VOLUME_IDENTIFIER_PREFIX = "lvm"

    _VOLUME_CLASS = LVMVolume


factory.Factory.RegisterVolumeSystem(LVMVolumeSystem)
