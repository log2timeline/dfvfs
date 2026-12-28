"""The RAW storage media image file-like object implementation."""

import pysmraw

from dfvfs.file_io import file_object_io
from dfvfs.lib import raw_helper


class RawFile(file_object_io.SegmentedImageFileObjectIO):
    """File input/output (IO) object using pysmraw."""

    _GLOB_PATH_SPEC_FUNCTION = staticmethod(raw_helper.RawGlobPathSpec)
    _HANDLE_CLASS = pysmraw.handle
    _NATIVE_GLOB_FUNCTION = staticmethod(pysmraw.glob)
