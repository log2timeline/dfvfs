"""The APFS directory implementation."""

from dfvfs.path import apfs_path_spec
from dfvfs.vfs import directory


class APFSDirectory(directory.SubFileEntryDirectory):
    """File system directory that uses pyfsapfs."""

    _IDENTIFIER_ATTRIBUTE = "identifier"
    _PATH_SPEC_CLASS = apfs_path_spec.APFSPathSpec
    _PATH_SPEC_IDENTIFIER_ARGUMENT = "identifier"
