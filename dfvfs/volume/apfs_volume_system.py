"""The Apple File System (APFS) volume system."""

from dfvfs.lib import definitions
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class APFSVolume(volume_system.FileEntryVolume):
    """Volume that uses pyfsapfs."""

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        fsapfs_volume = self._file_entry.GetAPFSVolume()

        volume_attribute = volume_system.VolumeAttribute(
            "identifier", fsapfs_volume.identifier
        )
        self._AddAttribute(volume_attribute)

        volume_attribute = volume_system.VolumeAttribute("name", fsapfs_volume.name)
        self._AddAttribute(volume_attribute)

        # TODO: implement in pyfsapfs
        # TODO: add support for creation time
        # TODO: add support for volume size


class APFSVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pyfsapfs."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_APFS_CONTAINER

    VOLUME_IDENTIFIER_PREFIX = "apfs"

    _VOLUME_CLASS = APFSVolume


factory.Factory.RegisterVolumeSystem(APFSVolumeSystem)
