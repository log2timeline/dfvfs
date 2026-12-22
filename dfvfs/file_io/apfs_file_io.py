"""The Apple File System (APFS) file-like object implementation."""

from dfvfs.file_io import file_object_io


class APFSFile(file_object_io.FileEntryFileObjectIO):
    """File input/output (IO) object using pyfsapfs.file_entry."""

    _FILE_ENTRY_METHOD_NAME = "GetAPFSFileEntry"
    _FILE_SYSTEM_NAME = "APFS"
