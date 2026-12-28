"""The GUID Partition Table (GPT) file-like object implementation."""

from dfvfs.file_io import data_range_io
from dfvfs.lib import errors
from dfvfs.resolver import resolver


class GPTFile(data_range_io.DataRange):
    """File input/output (IO) object using pyvsgpt."""

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None
        self._vsgpt_partition = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._vsgpt_partition = None
        self._file_system = None

    def _Open(self):
        """Opens the file-like object defined by path specification.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        file_system = resolver.Resolver.OpenFileSystem(
            self._path_spec, resolver_context=self._resolver_context
        )
        entry_index = file_system.GetEntryIndexByPathSpec(self._path_spec)
        if entry_index is None:
            raise errors.PathSpecError(
                "Unable to retrieve entry index from path specification."
            )

        vsgpt_volume = file_system.GetGPTVolume()

        if not vsgpt_volume.has_partition_with_identifier(entry_index):
            raise errors.PathSpecError(
                f"Missing GPT partition with entry index: {entry_index:d}"
            )

        self._file_system = file_system
        self._vsgpt_partition = vsgpt_volume.get_partition_by_identifier(entry_index)

        # Note that using pass-through IO in Python is faster than using
        # the vsgpt_partition read and seek methods.
        range_offset = self._vsgpt_partition.get_volume_offset()
        range_size = self._vsgpt_partition.get_size()
        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )
        parent_size = file_object.get_size()
        if parent_size is not None and range_offset + range_size > parent_size:
            range_size = max(0, parent_size - range_offset)
        self._SetRange(range_offset, range_size)
        self._file_object = file_object
