"""The Virtual Hard Disk image file-like object."""

import pyvhdi

from dfvfs.file_io import file_object_io


class VHDIFile(file_object_io.DifferentialImageFileObjectIO):
    """File input/output (IO) object using pyvhdi."""

    def _GetRawParentFilename(self, native_file):
        """Retrieves the raw parent filename from a VHDI file object.

        Args:
          native_file (pyvhdi.file): VHDI file.

        Returns:
          str: raw parent filename.
        """
        return native_file.parent_filename

    def _HasParentImage(self, native_file):
        """Determines if a VHDI file object references a parent image.

        Args:
          native_file (pyvhdi.file): VHDI file.

        Returns:
          bool: True if the VHDI image has a parent image.
        """
        return bool(native_file.parent_identifier)

    def _NewNativeFile(self):
        """Creates a new pyvhdi.file instance.

        Returns:
          pyvhdi.file: VHDI file object.
        """
        return pyvhdi.file()
