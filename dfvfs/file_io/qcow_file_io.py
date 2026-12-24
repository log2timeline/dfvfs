"""The QCOW image file-like object."""

import pyqcow

from dfvfs.file_io import file_object_io


class QCOWFile(file_object_io.DifferentialImageFileObjectIO):
    """File input/output (IO) object using pyqcow."""

    _PARENT_FILENAME_ERROR = "Unsupported backing filename."

    @property
    def _parent_qcow_files(self):
        """list[pyqcow.file]: opened parent QCOW file objects."""
        return self._parent_files

    @_parent_qcow_files.setter
    def _parent_qcow_files(self, value):
        """Sets the list of opened parent QCOW file objects."""
        self._parent_files = value

    def _GetRawParentFilename(self, native_file):
        """Retrieves the raw backing filename from a QCOW file object.

        Args:
          native_file (pyqcow.file): QCOW file.

        Returns:
          str: raw backing filename.
        """
        return native_file.backing_filename

    def _HasParentImage(self, native_file):
        """Determines if a QCOW file object references a backing image.

        Args:
          native_file (pyqcow.file): QCOW file.

        Returns:
          bool: True if the QCOW image has a backing image.
        """
        return bool(native_file.backing_filename)

    def _NewNativeFile(self):
        """Creates a new pyqcow.file instance.

        Returns:
          pyqcow.file: QCOW file object.
        """
        return pyqcow.file()
