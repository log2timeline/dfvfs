"""The Overlay path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class OverlayPathSpec(path_spec.PathSpec):
    """Overlay path specification.

    Attributes:
      location (str): location within the overlay file system.
      lower_path_specs (tuple[PathSpec, ...]): ordered lower layer path
          specifications from top to bottom.
      upper_path_spec (PathSpec): optional upper layer path specification.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OVERLAY

    def __init__(
        self,
        location=None,
        lower_path_specs=None,
        upper_path_spec=None,
        parent=None,
        **kwargs,
    ):
        """Initializes an Overlay path specification.

        Note that the overlay path specification cannot have a parent.

        Args:
          location (Optional[str]): location within the overlay file system.
          lower_path_specs (Optional[list[PathSpec]|tuple[PathSpec, ...]]):
              lower layer path specifications, ordered from top to bottom.
          upper_path_spec (Optional[PathSpec]): upper layer path specification.
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          TypeError: when lower_path_specs or upper_path_spec has an unsupported
              type.
          ValueError: when location is missing, parent is set, no layers are
              provided, or layer path specifications are not unique.
        """
        if parent is not None:
            raise ValueError("Parent value set.")

        if not location:
            raise ValueError("Missing location value.")

        if not isinstance(location, str):
            raise TypeError("Unsupported location type.")

        if lower_path_specs is None:
            normalized_lower = ()
        elif isinstance(lower_path_specs, (list, tuple)):
            for layer_path_spec in lower_path_specs:
                if not isinstance(layer_path_spec, path_spec.PathSpec):
                    raise TypeError("Unsupported lower_path_specs element type.")
            normalized_lower = tuple(lower_path_specs)
        else:
            raise TypeError("Unsupported lower_path_specs type.")

        if upper_path_spec is not None and not isinstance(
            upper_path_spec, path_spec.PathSpec
        ):
            raise TypeError("Unsupported upper_path_spec type.")

        combined_layers = (
            (upper_path_spec,) if upper_path_spec is not None else ()
        ) + normalized_lower
        if not combined_layers:
            raise ValueError("Missing lower_path_specs and upper_path_spec values.")

        if len(set(combined_layers)) != len(combined_layers):
            raise ValueError("Lower and upper path specifications must be unique.")

        super().__init__(parent=None, **kwargs)
        self.location = location
        self.lower_path_specs = normalized_lower
        self.upper_path_spec = upper_path_spec

    @classmethod
    def _FormatLayerComparable(cls, layer_path_spec):
        """Formats a layer path specification comparable string onto one line.

        Args:
          layer_path_spec (PathSpec): layer path specification.

        Returns:
          str: single-line comparable representation.
        """
        return layer_path_spec.comparable.strip().replace("\n", "; ")

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        string_parts = [f"location: {self.location:s}"]

        if self.upper_path_spec is not None:
            upper_comparable = self._FormatLayerComparable(self.upper_path_spec)
            string_parts.append(f"upper: ({upper_comparable:s})")

        if self.lower_path_specs:
            lower_comparables = ", ".join(
                f"({self._FormatLayerComparable(layer_path_spec):s})"
                for layer_path_spec in self.lower_path_specs
            )
            string_parts.append(f"lower: [{lower_comparables:s}]")

        return self._GetComparable(sub_comparable_string=", ".join(string_parts))

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, tuple]: type indicator and structured key including layers.
        """
        upper_key = (
            self.upper_path_spec.GetComparableTuple()
            if self.upper_path_spec is not None
            else None
        )
        lower_keys = tuple(
            layer_path_spec.GetComparableTuple()
            for layer_path_spec in self.lower_path_specs
        )
        return (self.type_indicator, (self.location, upper_key, lower_keys))


factory.Factory.RegisterPathSpec(OverlayPathSpec)
