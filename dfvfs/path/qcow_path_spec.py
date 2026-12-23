"""The QCOW image path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import path_spec


class QCOWPathSpec(path_spec.ParentOnlyPathSpec):
    """QCOW image path specification."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_QCOW


factory.Factory.RegisterPathSpec(QCOWPathSpec)
