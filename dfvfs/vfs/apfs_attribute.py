"""The APFS attribute implementation."""

from dfvfs.vfs import attribute


class APFSExtendedAttribute(attribute.LibyalExtendedAttribute):
    """APFS extended attribute that uses pyfsapfs."""

    _BACKEND_NAME = "pyfsapfs"
