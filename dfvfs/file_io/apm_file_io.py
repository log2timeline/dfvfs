"""The Apple Partition Map (APM) file-like object implementation."""

from dfvfs.file_io import data_range_io
from dfvfs.lib import apm_helper
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class APMFile(data_range_io.DataRange):
    """File input/output (IO) object using pyvsapm."""

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None
        self._vsapm_partition = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._vsapm_partition = None
        self._file_system = None

    def _Open(self):
        """Opens the file-like object defined by path specification.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        entry_index = apm_helper.APMPathSpecGetEntryIndex(self._path_spec)
        if entry_index is None:
            raise errors.PathSpecError(
                "Unable to retrieve entry index from path specification."
            )

        self._file_system = resolver.Resolver.OpenFileSystem(
            self._path_spec, resolver_context=self._resolver_context
        )
        vsapm_volume = self._file_system.GetAPMVolume()

        if entry_index < 0 or entry_index >= vsapm_volume.number_of_partitions:
            raise errors.PathSpecError(
                f"Unable to retrieve APM partition: {entry_index:d} from path "
                f"specification."
            )

        self._vsapm_partition = vsapm_volume.get_partition(entry_index)

        # Note that using pass-through IO in Python is faster than using
        # the vsapm_partition read and seek methods.
        range_offset = self._vsapm_partition.get_volume_offset()
        range_size = self._vsapm_partition.get_size()
        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )
        parent_size = file_object.get_size()
        if parent_size is not None and range_offset + range_size > parent_size:
            range_size = max(0, parent_size - range_offset)
        self._SetRange(range_offset, range_size)
        self._file_object = file_object
