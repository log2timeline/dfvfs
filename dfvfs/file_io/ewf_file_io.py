"""The EWF image file-like object."""

import pyewf

from dfvfs.file_io import file_object_io
from dfvfs.lib import ewf_helper


class EWFFile(file_object_io.SegmentedImageFileObjectIO):
    """File input/output (IO) object using pyewf."""

    _GLOB_PATH_SPEC_FUNCTION = staticmethod(ewf_helper.EWFGlobPathSpec)
    _HANDLE_CLASS = pyewf.handle
    _NATIVE_GLOB_FUNCTION = staticmethod(pyewf.glob)
