"""The Keramics path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class KeramicsPathSpec(path_spec.PathSpec):
    """Keramics path specification.

    Attributes:
      data_stream (str): data stream name.
      location (object): location.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_KERAMICS

    def __init__(self, data_stream=None, location=None, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          data_stream (Optional[str]): data stream name.
          location (Optional[object]): location.
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when location is not set.
        """
        if not location:
            raise ValueError("Missing location.")

        super().__init__(parent=parent, **kwargs)
        self.data_stream = data_stream
        self.location = location

    @classmethod
    def GetRootLocationString(cls, pykeramics_location):
        """Retrieves a string identifying the root of a Keramics VfsLocation.

        Args:
          pykeramics_location (object): Keramics VfsLocation or string.

        Returns:
          str: string identifying the Keramics VFS root.
        """
        root_path = getattr(pykeramics_location, "path", None)
        if root_path is not None:
            try:
                visited = 0
                while not root_path.is_root() and visited < 4096:
                    next_path = root_path.new_with_parent_directory()
                    if next_path == root_path:
                        break
                    root_path = next_path
                    visited += 1
                root_location = pykeramics_location.new_with_parent(root_path)
                to_string = getattr(root_location, "to_string", None)
                if callable(to_string):
                    # pylint: disable=not-callable
                    return to_string()
                return str(root_location)
            except (AttributeError, RuntimeError):
                pass

        to_string = getattr(pykeramics_location, "to_string", None)
        if callable(to_string):
            # pylint: disable=not-callable
            return to_string()
        return str(pykeramics_location)

    def _GetLocationString(self):
        """Retrieves a deterministic string representation of the location.

        Returns:
          str: location string.
        """
        to_string = getattr(self.location, "to_string", None)
        if callable(to_string):
            # pylint: disable=not-callable
            return to_string()
        return str(self.location)

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, tuple]: type indicator and attribute tuple.
        """
        return (
            self.type_indicator,
            (self._GetLocationString(), self.data_stream or None),
        )

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        location_string = self._GetLocationString()
        string_parts = [f"location: {location_string:s}"]
        if self.data_stream:
            string_parts.append(f"data stream: {self.data_stream:s}")
        return self._GetComparable(sub_comparable_string=", ".join(string_parts))


factory.Factory.RegisterPathSpec(KeramicsPathSpec)
