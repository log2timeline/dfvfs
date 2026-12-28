"""The SleuthKit (TSK) partition file system implementation."""

import pytsk3

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import tsk_image
from dfvfs.lib import tsk_partition
from dfvfs.path import tsk_partition_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import tsk_partition_file_entry


class TSKPartitionFileSystem(file_system.FileSystem):
    """Class that implements a file system object using pytsk3."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TSK_PARTITION

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system object.

        Args:
          resolver_context (Context): a resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_object = None
        self._tsk_volume = None

    def _Close(self):
        """Closes the file system object.

        Raises:
          OSError: if the close failed.
        """
        self._tsk_volume = None
        self._file_object = None

    def _Open(self, mode="rb"):
        """Opens the file system object defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which represents
              read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system object could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )
        tsk_image_object = tsk_image.TSKFileSystemImage(
            file_object, sector_size=self._path_spec.sector_size
        )
        tsk_volume = pytsk3.Volume_Info(tsk_image_object)

        self._file_object = file_object
        self._tsk_volume = tsk_volume

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          bool: True if the file entry exists or false otherwise.
        """
        tsk_vs_part, _ = tsk_partition.GetTSKVsPartByPathSpec(
            self._tsk_volume, path_spec
        )
        # The virtual root file has no corresponding TSK volume system part object but
        # should have a location.
        if tsk_vs_part is None:
            if (
                getattr(path_spec, "part_index", None) is not None
                or getattr(path_spec, "start_offset", None) is not None
            ):
                return False
            location = getattr(path_spec, "location", None)
            return location is not None and location == self.LOCATION_ROOT

        return True

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          TSKPartitionFileEntry: a file entry or None of not available.
        """
        tsk_vs_part, partition_index = tsk_partition.GetTSKVsPartByPathSpec(
            self._tsk_volume, path_spec
        )
        location = getattr(path_spec, "location", None)

        # The virtual root file has no corresponding TSK volume system part object but
        # should have a location.
        if tsk_vs_part is None:
            if (
                getattr(path_spec, "part_index", None) is not None
                or getattr(path_spec, "start_offset", None) is not None
            ):
                return None
            if location is None or location != self.LOCATION_ROOT:
                return None

            return tsk_partition_file_entry.TSKPartitionFileEntry(
                self._resolver_context, self, path_spec, is_root=True, is_virtual=True
            )

        part_index = getattr(path_spec, "part_index", None)
        resolved_by_location = (
            part_index is None
            and tsk_partition.TSKPartitionLocationGetIndex(location) is not None
        )
        if not resolved_by_location:
            if partition_index is not None:
                partition_number = (
                    tsk_partition.TSKVolumeGetPartitionIndex(
                        self._tsk_volume, tsk_vs_part, partition_index
                    )
                    + 1
                )
                canonical_location = f"/p{partition_number:d}"
            else:
                canonical_location = None

            if canonical_location != location:
                path_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
                    location=canonical_location,
                    parent=path_spec.parent,
                    part_index=part_index,
                    sector_size=getattr(path_spec, "sector_size", None),
                    start_offset=getattr(path_spec, "start_offset", None),
                )

        return tsk_partition_file_entry.TSKPartitionFileEntry(
            self._resolver_context, self, path_spec, tsk_vs_part=tsk_vs_part
        )

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          TSKPartitionFileEntry: a file entry or None of not available.
        """
        path_spec = tsk_partition_path_spec.TSKPartitionPathSpec(
            location=self.LOCATION_ROOT,
            parent=self._path_spec.parent,
            sector_size=getattr(self._path_spec, "sector_size", None),
        )
        return self.GetFileEntryByPathSpec(path_spec)

    def GetTSKVolume(self):
        """Retrieves the TSK volume object.

        Returns:
          pytsk3.Volume_Info: a TSK volume object.
        """
        return self._tsk_volume
