"""The CPIO directory implementation."""

from dfvfs.path import cpio_path_spec
from dfvfs.vfs import directory


class CPIODirectory(directory.ArchiveDirectory):
    """File system directory that uses CPIOArchiveFile."""

    _PATH_SPEC_CLASS = cpio_path_spec.CPIOPathSpec
