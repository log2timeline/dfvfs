"""The EXT directory implementation."""

from dfvfs.path import ext_path_spec
from dfvfs.vfs import directory


class EXTDirectory(directory.SubFileEntryDirectory):
    """File system directory that uses pyfsext."""

    _IDENTIFIER_ATTRIBUTE = "inode_number"
    _PATH_SPEC_CLASS = ext_path_spec.EXTPathSpec
    _PATH_SPEC_IDENTIFIER_ARGUMENT = "inode"
