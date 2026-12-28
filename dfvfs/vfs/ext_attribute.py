"""The EXT attribute implementation."""

from dfvfs.vfs import attribute


class EXTExtendedAttribute(attribute.LibyalExtendedAttribute):
    """EXT extended attribute that uses pyfsext."""

    _BACKEND_NAME = "pyfsext"
