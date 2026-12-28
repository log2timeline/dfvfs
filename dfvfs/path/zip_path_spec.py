"""The ZIP archive file path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import location_path_spec


class ZipPathSpec(location_path_spec.ParentLocationPathSpec):
    """ZIP archive file path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ZIP


factory.Factory.RegisterPathSpec(ZipPathSpec)
