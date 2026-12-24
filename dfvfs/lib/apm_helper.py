"""Helper functions for Apple Partition Map (APM) support."""

from dfvfs.lib import image_helper


def APMPathSpecGetEntryIndex(path_spec):
    """Retrieves the entry index from the path specification.

    Args:
      path_spec (PathSpec): path specification.

    Returns:
      int: entry index or None if not available.
    """
    return image_helper.GetPathSpecIndex(path_spec, "entry_index", "/p")
