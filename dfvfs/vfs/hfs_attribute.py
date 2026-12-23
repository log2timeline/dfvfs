"""The HFS attribute implementation."""

from dfvfs.vfs import attribute


class HFSExtendedAttribute(attribute.LibyalExtendedAttribute):
    """HFS extended attribute that uses pyfshfs."""

    _BACKEND_NAME = "pyfshfs"
