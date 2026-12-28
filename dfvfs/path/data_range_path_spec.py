"""The data range path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class DataRangePathSpec(path_spec.PathSpec):
    """Data range path specification.

    Attributes:
      range_offset (int): start offset of the data range.
      range_size (int): size of the data range.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_DATA_RANGE

    def __init__(self, parent=None, range_offset=None, range_size=None, **kwargs):
        """Initializes a path specification.

        Note that the data range path specification must have a parent.

        Args:
          parent (Optional[PathSpec]): parent path specification.
          range_offset (Optional[int]): start offset of the data range.
          range_size (Optional[int]): size of the data range.

        Raises:
          ValueError: when range offset, range offset or parent are not set.
        """
        if range_offset is None or range_size is None or not parent:
            raise ValueError("Missing range offset, range size or parent value.")

        if (
            isinstance(range_offset, bool)
            or not isinstance(range_offset, int)
            or range_offset < 0
        ):
            raise ValueError(
                f"Invalid range offset: {range_offset!s} value out of bounds."
            )

        if (
            isinstance(range_size, bool)
            or not isinstance(range_size, int)
            or range_size < 0
        ):
            raise ValueError(f"Invalid range size: {range_size!s} value out of bounds.")

        super().__init__(parent=parent, **kwargs)
        self.range_offset = range_offset
        self.range_size = range_size

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        return self._GetComparable(
            sub_comparable_string=(
                f"range_offset: 0x{self.range_offset:08x}, range_size: "
                f"0x{self.range_size:08x}"
            )
        )


factory.Factory.RegisterPathSpec(DataRangePathSpec)
