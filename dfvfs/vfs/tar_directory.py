"""The TAR directory implementation."""

from dfvfs.path import tar_path_spec
from dfvfs.vfs import directory


class TARDirectory(directory.ArchiveDirectory):
    """File system directory that uses tarfile."""

    _PATH_SPEC_CLASS = tar_path_spec.TARPathSpec
