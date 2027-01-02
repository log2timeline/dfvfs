"""The Logical Volume Manager (LVM) file system implementation."""

import pyvslvm

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import image_helper
from dfvfs.path import lvm_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import lvm_file_entry


class LVMFileSystem(file_system.FileSystem):
    """File system that uses pyvslvm."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_LVM

    _LVM_LOCATION_PREFIX = "/lvm"

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_object = None
        self._vslvm_handle = None
        self._vslvm_volume_group = None

    def _Close(self):
        """Closes the file system object.

        Raises:
          OSError: if the close failed.
        """
        self._vslvm_volume_group = None
        self._vslvm_handle.close()
        self._vslvm_handle = None
        self._file_object = None

    def _Open(self, mode="rb"):
        """Opens the file system object defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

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

        vslvm_handle = pyvslvm.handle()
        vslvm_handle.open_file_object(file_object)
        succeeded = False
        try:
            # TODO: implement multi physical volume support.
            vslvm_handle.open_physical_volume_files_as_file_objects([file_object])
            vslvm_volume_group = vslvm_handle.get_volume_group()
            succeeded = True
        finally:
            if not succeeded:
                vslvm_handle.close()

        self._file_object = file_object
        self._vslvm_handle = vslvm_handle
        self._vslvm_volume_group = vslvm_volume_group

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.
        """
        volume_index = self.GetVolumeIndexByPathSpec(path_spec)

        # The virtual root file has no corresponding volume index but
        # should have a location.
        if volume_index is None:
            if getattr(path_spec, "volume_index", None) is not None:
                return False
            location = getattr(path_spec, "location", None)
            return location is not None and location == self.LOCATION_ROOT

        return 0 <= volume_index < self._vslvm_volume_group.number_of_logical_volumes

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          LVMFileEntry: a file entry or None if not available.
        """
        volume_index = self.GetVolumeIndexByPathSpec(path_spec)

        # The virtual root file has no corresponding volume index but
        # should have a location.
        if volume_index is None:
            if getattr(path_spec, "volume_index", None) is not None:
                return None
            location = getattr(path_spec, "location", None)
            if location is None or location != self.LOCATION_ROOT:
                return None

            return lvm_file_entry.LVMFileEntry(
                self._resolver_context, self, path_spec, is_root=True, is_virtual=True
            )

        if (
            volume_index < 0
            or volume_index >= self._vslvm_volume_group.number_of_logical_volumes
        ):
            return None

        vslvm_logical_volume = self._vslvm_volume_group.get_logical_volume(volume_index)

        return lvm_file_entry.LVMFileEntry(
            self._resolver_context,
            self,
            path_spec,
            volume_index=volume_index,
            vslvm_logical_volume=vslvm_logical_volume,
        )

    def GetLVMLogicalVolumeByPathSpec(self, path_spec):
        """Retrieves a LVM logical volume for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyvslvm.logical_volume: a LVM logical volume or None if not available.
        """
        volume_index = self.GetVolumeIndexByPathSpec(path_spec)
        if (
            volume_index is None
            or volume_index < 0
            or volume_index >= self._vslvm_volume_group.number_of_logical_volumes
        ):
            return None

        return self._vslvm_volume_group.get_logical_volume(volume_index)

    def GetLVMVolumeGroup(self):
        """Retrieves the LVM volume group.

        Returns:
          pyvslvm.volume_group: a LVM volume group.
        """
        return self._vslvm_volume_group

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          LVMFileEntry: root file entry or None if not available.
        """
        path_spec = lvm_path_spec.LVMPathSpec(
            location=self.LOCATION_ROOT, parent=self._path_spec.parent
        )
        return self.GetFileEntryByPathSpec(path_spec)

    def GetVolumeIndexByPathSpec(self, path_spec):
        """Retrieves the volume index for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          int: volume index or None if the index cannot be determined.
        """
        volume_index = getattr(path_spec, "volume_index", None)
        location = getattr(path_spec, "location", None)

        if (
            volume_index is None
            and isinstance(location, str)
            and len(location) > 6
            and location[:5] == "/lvm{"
            and location[-1] == "}"
        ):
            for index, vslvm_logical_volume in enumerate(
                self._vslvm_volume_group.logical_volumes
            ):
                if vslvm_logical_volume.identifier == location[5:-1]:
                    return index

            return None

        return image_helper.GetPathSpecIndex(
            path_spec, "volume_index", self._LVM_LOCATION_PREFIX
        )
