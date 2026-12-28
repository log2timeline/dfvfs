"""Helper functions for Logical Volume Manager (LVM) support."""

from dfvfs.lib import image_helper


def LVMPathSpecGetVolumeIndex(path_spec):
    """Retrieves the volume index from the path specification.

    Args:
      path_spec (PathSpec): path specification.

    Returns:
      int: volume index or None if not available.
    """
    return image_helper.GetPathSpecIndex(path_spec, "volume_index", "/lvm")
