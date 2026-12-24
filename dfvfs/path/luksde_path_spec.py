"""The LUKS Drive Encryption path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class LUKSDEPathSpec(path_spec.PathSpec):
    """LUKSDE path specification.

    Attributes:
      password (str): password.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_LUKSDE

    def __init__(self, parent=None, password=None, **kwargs):
        """Initializes a path specification.

        Note that the LUKSDE path specification must have a parent.

        Args:
          parent (Optional[PathSpec]): parent path specification.
          password (Optional[str]): password.

        Raises:
          ValueError: when parent is not set.
        """
        if not parent:
            raise ValueError("Missing parent value.")

        super().__init__(parent=parent, **kwargs)
        self.password = password

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        return self._GetComparable()


factory.Factory.RegisterPathSpec(LUKSDEPathSpec)
