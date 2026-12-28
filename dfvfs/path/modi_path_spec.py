"""The Mac OS disk image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class MODIPathSpec(path_spec.ParentOnlyPathSpec):
    """Mac OS disk image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_MODI


factory.Factory.RegisterPathSpec(MODIPathSpec)
