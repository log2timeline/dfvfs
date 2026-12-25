"""The LUKS Drive Encryption file-like object."""

import pyluksde

from dfvfs.file_io import file_object_io
from dfvfs.lib import luksde_helper


class LUKSDEFile(file_object_io.EncryptedVolumeFileObjectIO):
    """File input/output (IO) object using pyluksde."""

    _OPEN_VOLUME_FUNCTION = staticmethod(luksde_helper.LUKSDEOpenVolume)
    _VOLUME_CLASS = pyluksde.volume
