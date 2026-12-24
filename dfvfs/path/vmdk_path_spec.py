"""The VMDK image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class VMDKPathSpec(path_spec.ParentOnlyPathSpec):
    """VMDK image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_VMDK


factory.Factory.RegisterPathSpec(VMDKPathSpec)
