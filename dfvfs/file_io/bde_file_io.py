"""The BitLocker Drive Encryption (BDE) file-like object."""

import pybde

from dfvfs.file_io import file_object_io
from dfvfs.lib import bde_helper
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class BDEFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pybde."""

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyvde.volume: BDE volume file-like object.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            path_spec.parent, resolver_context=self._resolver_context
        )
        bde_volume = pybde.volume()

        bde_helper.BDEOpenVolume(
            bde_volume, path_spec, file_object, resolver.Resolver.key_chain
        )

        if not bde_helper.BDEVolumeMatchesPathSpec(bde_volume, path_spec):
            bde_volume.close()
            raise errors.PathSpecError(
                "Path specification location does not match BDE volume."
            )

        return bde_volume

    @property
    def is_locked(self):
        """bool: True if the volume is locked.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._file_object.is_locked()
