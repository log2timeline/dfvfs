"""The BitLocker Drive Encryption (BDE) path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class BDEPathSpec(path_spec.PathSpec):
    """BDE path specification.

    Attributes:
      password (str): password.
      recovery_password (str): recovery password.
      startup_key (str): name of the startup key file.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BDE

    def __init__(
        self,
        parent=None,
        password=None,
        recovery_password=None,
        startup_key=None,
        **kwargs,
    ):
        """Initializes a path specification.

        Note that the BDE path specification must have a parent.

        Args:
          parent (Optional[PathSpec]): parent path specification.
          password (Optional[str]): password.
          recovery_password (Optional[str]): recovery password.
          startup_key (Optional[str]): name of the startup key file.

        Raises:
          ValueError: when parent is not set.
        """
        if not parent:
            raise ValueError("Missing parent value.")

        super().__init__(parent=parent, **kwargs)
        self.password = password
        self.recovery_password = recovery_password
        self.startup_key = startup_key

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        return self._GetComparable()


factory.Factory.RegisterPathSpec(BDEPathSpec)
