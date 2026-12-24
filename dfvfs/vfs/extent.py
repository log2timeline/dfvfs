"""The Virtual File System (VFS) extent."""

from dfvfs.lib import definitions


class Extent:
    """Extent.

    Attributes:
      extent_type (str): type of the extent, for example EXTENT_TYPE_SPARSE.
      offset (int): offset of the extent relative from the start of the file
          system in bytes.
      size (int): size of the extent in bytes.
    """

    def __init__(self, extent_type=None, offset=None, size=None):
        """Initializes an extent.

        Args:
          extent_type (Optional[str]): type of the extent, for example
              EXTENT_TYPE_SPARSE.
          offset (Optional[int]): offset of the extent relative from the start of
              the file system in bytes.
          size (Optional{int]): size of the extent in bytes.
        """
        super().__init__()
        self.extent_type = extent_type
        self.offset = offset
        self.size = size


def GetExtentsFromLibyalObject(
    libyal_object, allocated_extent_type=definitions.EXTENT_TYPE_DATA
):
    """Retrieves extents from a libyal file entry, data stream, or attribute.

    Args:
      libyal_object (object): libyal object providing get_extent() and either
          get_number_of_extents() or number_of_extents.
      allocated_extent_type (Optional[str]): extent type for non-sparse extents.

    Returns:
      list[Extent]: extents of the object.
    """
    try:
        get_number_of_extents = getattr(libyal_object, "get_number_of_extents", None)
        if get_number_of_extents is not None:
            number_of_extents = get_number_of_extents()
        else:
            number_of_extents = libyal_object.number_of_extents
    except OSError:
        return []

    extents = []
    for extent_index in range(number_of_extents):
        extent_offset, extent_size, extent_flags = libyal_object.get_extent(
            extent_index
        )
        if extent_flags & 0x1:
            extent_type = definitions.EXTENT_TYPE_SPARSE
        elif extent_flags & 0x2:
            extent_type = definitions.EXTENT_TYPE_COMPRESSED
        else:
            extent_type = allocated_extent_type

        extents.append(
            Extent(extent_type=extent_type, offset=extent_offset, size=extent_size)
        )

    return extents
