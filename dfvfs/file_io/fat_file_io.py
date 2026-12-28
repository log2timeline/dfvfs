"""The File Allocation Table (FAT) file-like object implementation."""

from dfvfs.file_io import file_object_io


class FATFile(file_object_io.FileEntryFileObjectIO):
    """File input/output (IO) object using pyfsfat.file_entry."""

    _FILE_ENTRY_METHOD_NAME = "GetFATFileEntry"
    _FILE_SYSTEM_NAME = "FAT"
