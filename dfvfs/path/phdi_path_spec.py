"""The PHDI image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class PHDIPathSpec(path_spec.ParentOnlyPathSpec):
    """PHDI image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_PHDI


factory.Factory.RegisterPathSpec(PHDIPathSpec)
