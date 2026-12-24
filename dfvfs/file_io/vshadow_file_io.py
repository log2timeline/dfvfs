"""The Volume Shadow Snapshots (VSS) file-like object implementation."""

from dfvfs.file_io import file_object_io
from dfvfs.lib import errors
from dfvfs.lib import vshadow_helper
from dfvfs.resolver import resolver


class VShadowFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyvshadow."""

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
          pyvshadow.store: a file-like object.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        store_index = vshadow_helper.VShadowPathSpecGetStoreIndex(path_spec)
        if store_index is None:
            raise errors.PathSpecError(
                "Unable to retrieve store index from path specification."
            )

        self._file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        vshadow_volume = self._file_system.GetVShadowVolume()

        if store_index < 0 or store_index >= vshadow_volume.number_of_stores:
            raise errors.PathSpecError(
                f"Unable to retrieve VSS store: {store_index:d} from path "
                f"specification."
            )

        vshadow_store = vshadow_volume.get_store(store_index)
        if not vshadow_store.has_in_volume_data():
            raise OSError(
                f"Unable to open VSS store: {store_index:d} without in-volume "
                f"stored data."
            )

        return vshadow_store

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

        return self._file_object.volume_size
