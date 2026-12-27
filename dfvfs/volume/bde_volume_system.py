"""The BitLocker Drive Encryption (BDE) volume system."""

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.volume import factory
from dfvfs.volume import volume_system


class BDEVolume(volume_system.Volume):
    """Volume that uses pybde."""

    def __init__(self, file_entry):
        """Initializes a BDE volume.

        Args:
          file_entry (BDEFileEntry): a BDE file entry.
        """
        super().__init__("bde1")
        self._file_entry = file_entry

    def _Parse(self):
        """Extracts attributes and extents from the volume."""
        bde_volume = self._file_entry.GetBDEVolume()

        volume_attribute = volume_system.VolumeAttribute(
            "identifier", bde_volume.identifier
        )
        self._AddAttribute(volume_attribute)

        # Note that the size of a locked BDE volume cannot be determined.
        if not bde_volume.is_locked():
            volume_extent = volume_system.VolumeExtent(0, bde_volume.size)
            self._extents.append(volume_extent)


class BDEVolumeSystem(volume_system.VolumeSystem):
    """Volume system that uses pybde."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BDE

    VOLUME_IDENTIFIER_PREFIX = "bde"

    def _Parse(self):
        """Extracts sections and volumes from the volume system.

        Raises:
          VolumeSystemError: if the volume system has not been opened.
        """
        if self._file_system is None:
            raise errors.VolumeSystemError("Volume system not opened.")

        root_file_entry = self._file_system.GetRootFileEntry()
        if not root_file_entry:
            return

        volume = BDEVolume(root_file_entry)
        self._AddVolume(volume)


factory.Factory.RegisterVolumeSystem(BDEVolumeSystem)
