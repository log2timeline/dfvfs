"""The EWF image path specification resolver helper implementation."""

from dfvfs.file_io import ewf_file_io
from dfvfs.lib import definitions
from dfvfs.resolver_helpers import manager
from dfvfs.resolver_helpers import resolver_helper


class EWFResolverHelper(resolver_helper.ResolverHelper):
    """EWF image resolver helper."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_EWF
    _FILE_OBJECT_CLASS = ewf_file_io.EWFFile


manager.ResolverHelperManager.RegisterHelper(EWFResolverHelper())
