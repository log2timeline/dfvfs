"""The XFS attribute implementation."""

from dfvfs.vfs import attribute


class XFSExtendedAttribute(attribute.LibyalExtendedAttribute):
    """XFS extended attribute that uses pyfsxfs."""

    _BACKEND_NAME = "pyfsxfs"
