"""The FAT directory implementation."""

from dfvfs.path import fat_path_spec
from dfvfs.vfs import directory


class FATDirectory(directory.SubFileEntryDirectory):
    """File system directory that uses pyfsfat."""

    _IDENTIFIER_ATTRIBUTE = "identifier"
    _PATH_SPEC_CLASS = fat_path_spec.FATPathSpec
    _PATH_SPEC_IDENTIFIER_ARGUMENT = "identifier"
