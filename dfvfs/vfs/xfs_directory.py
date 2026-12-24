"""The XFS directory implementation."""

from dfvfs.path import xfs_path_spec
from dfvfs.vfs import directory


class XFSDirectory(directory.SubFileEntryDirectory):
    """File system directory that uses pyfsxfs."""

    _IDENTIFIER_ATTRIBUTE = "inode_number"
    _PATH_SPEC_CLASS = xfs_path_spec.XFSPathSpec
    _PATH_SPEC_IDENTIFIER_ARGUMENT = "inode"
