"""The Seekable GZIP (SGZIP) image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class SGZIPPathSpec(path_spec.ParentOnlyPathSpec):
    """SGZIP image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SGZIP


factory.Factory.RegisterPathSpec(SGZIPPathSpec)
