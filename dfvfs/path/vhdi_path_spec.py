"""The Virtual Hard Disk image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class VHDIPathSpec(path_spec.ParentOnlyPathSpec):
    """Virtual Hard Disk image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_VHDI


factory.Factory.RegisterPathSpec(VHDIPathSpec)
