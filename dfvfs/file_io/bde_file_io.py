"""The BitLocker Drive Encryption (BDE) file-like object."""

import pybde

from dfvfs.file_io import file_object_io
from dfvfs.lib import bde_helper
from dfvfs.lib import errors


class BDEFile(file_object_io.EncryptedVolumeFileObjectIO):
    """File input/output (IO) object using pybde."""

    _OPEN_VOLUME_FUNCTION = staticmethod(bde_helper.BDEOpenVolume)
    _VOLUME_CLASS = pybde.volume

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pybde.volume: BDE volume file-like object.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        bde_volume = super()._OpenFileObject(path_spec)

        if not bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec):
            bde_volume.close()
            raise errors.PathSpecError(
                "Path specification location does not match BDE volume."
            )

        return bde_volume
