"""The Extended File System (EXT) file-like object implementation."""

from dfvfs.file_io import file_object_io


class EXTFile(file_object_io.FileEntryFileObjectIO):
    """File input/output (IO) object using pyfsext.file_entry."""

    _FILE_ENTRY_METHOD_NAME = "GetEXTFileEntry"
    _FILE_SYSTEM_NAME = "EXT"
