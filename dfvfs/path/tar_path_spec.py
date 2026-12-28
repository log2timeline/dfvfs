"""The TAR path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import location_path_spec


class TARPathSpec(location_path_spec.ParentLocationPathSpec):
    """TAR file path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TAR


factory.Factory.RegisterPathSpec(TARPathSpec)
