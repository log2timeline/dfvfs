"""The HFS directory implementation."""

from dfvfs.path import hfs_path_spec
from dfvfs.vfs import directory


class HFSDirectory(directory.SubFileEntryDirectory):
    """File system directory that uses pyfshfs."""

    _IDENTIFIER_ATTRIBUTE = "identifier"
    _PATH_SPEC_CLASS = hfs_path_spec.HFSPathSpec
    _PATH_SPEC_IDENTIFIER_ARGUMENT = "identifier"
