"""The operating system path specification implementation."""

import os

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import location_path_spec
from dfvfs.path import path_spec


class OSPathSpec(location_path_spec.LocationPathSpec):
    """Operating system path specification."""

    _IS_SYSTEM_LEVEL = True
    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OS

    def __init__(self, location=None, **kwargs):
        """Initializes a path specification.

        Note that the operating system path specification cannot have a parent.

        Args:
          location (Optional[str]): operating system specific location string,
              for example /opt/dfvfs or C:\\Opt\\dfvfs.

        Raises:
          TypeError: when parent is not a PathSpec.
          ValueError: when location is not set or parent is set with an unsupported
              path specification type.
        """
        if not location:
            raise ValueError("Missing location value.")

        parent = None
        if "parent" in kwargs:
            parent = kwargs["parent"]
            del kwargs["parent"]

        if parent is None:
            # Within the path specification the path should be absolute.
            location = os.path.abspath(location)

        elif not isinstance(parent, path_spec.PathSpec):
            raise TypeError("Unsupported parent type.")

        elif parent.type_indicator != definitions.TYPE_INDICATOR_MOUNT:
            raise ValueError(
                f"Unsupported parent type indicator: {parent.type_indicator:s}."
            )

        super().__init__(location=location, parent=parent, **kwargs)


factory.Factory.RegisterPathSpec(OSPathSpec)
