"""Helper functions for Volume Shadow Snapshots (VSS) support."""

from dfvfs.lib import image_helper


def VShadowPathSpecGetStoreIndex(path_spec):
    """Retrieves the store index from the path specification.

    Args:
      path_spec (PathSpec): path specification.

    Returns:
      int: store index or None if not available.
    """
    return image_helper.GetPathSpecIndex(path_spec, "store_index", "/vss")
