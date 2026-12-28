"""The EWF image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class EWFPathSpec(path_spec.ParentOnlyPathSpec):
    """EWF image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_EWF


factory.Factory.RegisterPathSpec(EWFPathSpec)
