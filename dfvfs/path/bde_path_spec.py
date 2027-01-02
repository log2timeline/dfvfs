"""The BitLocker Drive Encryption (BDE) path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class BDEPathSpec(path_spec.PathSpec):
    """BDE path specification.

    Attributes:
      location (str): location.
      password (str): password.
      recovery_password (str): recovery password.
      startup_key (str): name of the startup key file.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BDE

    def __init__(
        self,
        location=None,
        parent=None,
        password=None,
        recovery_password=None,
        startup_key=None,
        **kwargs,
    ):
        """Initializes a path specification.

        Note that the BDE path specification must have a parent.

        Args:
          location (Optional[str]): location, such as "/bde1" or "/bde{GUID}".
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
        self.location = location
        self.password = password
        self.recovery_password = recovery_password
        self.startup_key = startup_key

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, str]: type indicator and location.
        """
        return (self.type_indicator, self.location)

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        sub_comparable_string = ""
        if self.location is not None:
            sub_comparable_string = f"location: {self.location:s}"

        return self._GetComparable(sub_comparable_string=sub_comparable_string)


factory.Factory.RegisterPathSpec(BDEPathSpec)
