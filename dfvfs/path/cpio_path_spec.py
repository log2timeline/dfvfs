"""The CPIO path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import location_path_spec


class CPIOPathSpec(location_path_spec.ParentLocationPathSpec):
    """CPIO file path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_CPIO


factory.Factory.RegisterPathSpec(CPIOPathSpec)
