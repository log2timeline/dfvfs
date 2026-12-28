"""The location-based path specification implementation."""

from dfvfs.path import path_spec


class LocationPathSpec(path_spec.PathSpec):
    """Base class for location-based path specifications.

    Attributes:
      location (str): location.
    """

    def __init__(self, location=None, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          location (Optional[str]): location.
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when location is not set.
        """
        if not location:
            raise ValueError("Missing location value.")

        super().__init__(parent=parent, **kwargs)
        self.location = location

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, str]: type indicator and location.
        """
        return (self.type_indicator, self.location)

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        return self._GetComparable(
            sub_comparable_string=(f"location: {self.location:s}")
        )


class ParentLocationPathSpec(LocationPathSpec):
    """Base class for location-based path specifications requiring a parent."""

    def __init__(self, location=None, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          location (Optional[str]): internal location string prefixed with a
              path separator character.
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when location or parent is not set.
        """
        if not parent:
            raise ValueError("Missing parent value.")

        super().__init__(location=location, parent=parent, **kwargs)
