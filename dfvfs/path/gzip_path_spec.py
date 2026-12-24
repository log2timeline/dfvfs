"""The gzip file path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class GzipPathSpec(path_spec.ParentOnlyPathSpec):
    """Gzip file path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_GZIP


factory.Factory.RegisterPathSpec(GzipPathSpec)
