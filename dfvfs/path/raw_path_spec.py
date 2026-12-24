"""The RAW storage media image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class RawPathSpec(path_spec.ParentOnlyPathSpec):
    """RAW storage media image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_RAW


factory.Factory.RegisterPathSpec(RawPathSpec)
