"""The ZIP directory implementation."""

from dfvfs.path import zip_path_spec
from dfvfs.vfs import directory


class ZIPDirectory(directory.ArchiveDirectory):
    """File system directory that uses zipfile."""

    _PATH_SPEC_CLASS = zip_path_spec.ZipPathSpec
