"""The BitLocker Drive Encryption (BDE) file-like object."""

import pybde

from dfvfs.file_io import file_object_io
from dfvfs.lib import bde_helper


class BDEFile(file_object_io.EncryptedVolumeFileObjectIO):
    """File input/output (IO) object using pybde."""

    _OPEN_VOLUME_FUNCTION = staticmethod(bde_helper.BDEOpenVolume)
    _VOLUME_CLASS = pybde.volume
