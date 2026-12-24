"""The Core Storage (CS) file-like object."""

from dfvfs.file_io import file_object_io
from dfvfs.lib import cs_helper
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class CSFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyfvde."""

    _CLOSE_FILE_OBJECT = False

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._file_system = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyfvde.logical_volume: a file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened or the Core Storage
              logical volume could not be retrieved or unlocked.
          PathSpecError: if the path specification is incorrect.
        """
        volume_index = cs_helper.CSPathSpecGetVolumeIndex(path_spec)
        if volume_index is None:
            raise errors.PathSpecError(
                "Unable to retrieve volume index from path specification."
            )

        self._file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        fvde_volume_group = self._file_system.GetFVDEVolumeGroup()

        if (
            volume_index < 0
            or volume_index >= fvde_volume_group.number_of_logical_volumes
        ):
            raise errors.PathSpecError(
                f"Unable to retrieve logical volume index: {volume_index:d} from "
                f"path specification."
            )

        fvde_logical_volume = fvde_volume_group.get_logical_volume(volume_index)

        try:
            is_locked = not cs_helper.CSUnlockLogicalVolume(
                fvde_logical_volume, path_spec, resolver.Resolver.key_chain
            )
        except OSError as exception:
            raise OSError(f"Unable to unlock volume with error: {exception!s}")

        if is_locked:
            raise OSError("Unable to unlock volume.")

        return fvde_logical_volume

    @property
    def is_locked(self):
        """bool: True if the volume is locked.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._file_object.is_locked()

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._file_object.size
