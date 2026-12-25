"""The Logical Volume Manager (LVM) directory implementation."""

from dfvfs.path import lvm_path_spec
from dfvfs.vfs import directory


class LVMDirectory(directory.Directory):
    """File system directory that uses pyvslvm."""

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          LVMPathSpec: a path specification.
        """
        # Only the virtual root file has directory entries.
        volume_index = self._file_system.GetVolumeIndexByPathSpec(self.path_spec)
        if volume_index is None:
            location = getattr(self.path_spec, "location", None)
            if location and location == self._file_system.LOCATION_ROOT:
                vslvm_volume_group = self._file_system.GetLVMVolumeGroup()

                for volume_index in range(vslvm_volume_group.number_of_logical_volumes):
                    lvm_volume_index = volume_index + 1
                    lvm_volume_location = f"/lvm{lvm_volume_index:d}"
                    yield lvm_path_spec.LVMPathSpec(
                        location=lvm_volume_location,
                        parent=self.path_spec.parent,
                        volume_index=volume_index,
                    )
