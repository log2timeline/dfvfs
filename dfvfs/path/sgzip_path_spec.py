"""The Seekable GZIP (SGZIP) image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class SGZIPPathSpec(path_spec.PathSpec):
    """SGZIP image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SGZIP

    def __init__(self, parent=None, **kwargs):
        """Initializes a path specification.

        Note that the SGZIP path specification must have a parent.

        Args:
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when parent is not set.
        """
        if not parent:
            raise ValueError("Missing parent value.")

        super().__init__(parent=parent, **kwargs)


factory.Factory.RegisterPathSpec(SGZIPPathSpec)
