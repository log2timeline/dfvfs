"""The X File System (XFS) file-like object implementation."""

from dfvfs.file_io import file_object_io


class XFSFile(file_object_io.FileEntryFileObjectIO):
    """File input/output (IO) object using pyfsxfs.file_entry."""

    _FILE_ENTRY_METHOD_NAME = "GetXFSFileEntry"
    _FILE_SYSTEM_NAME = "XFS"
