"""The QCOW image path specification resolver helper implementation."""

from dfvfs.file_io import qcow_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class QCOWResolverHelper(resolver_helper.ResolverHelper):
    """QCOW image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_QCOW
    _FILE_OBJECT_CLASS = qcow_file_io.QCOWFile


manager.ResolverHelperManager.RegisterHelper(QCOWResolverHelper())
