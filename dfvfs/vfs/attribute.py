"""The Virtual File System (VFS) attribute interface."""

import os

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.vfs import extent


class Attribute:
    """Attribute interface."""

    @property
    def type_indicator(self):
        """str: type indicator or None if not known."""
        return getattr(self, "TYPE_INDICATOR", None)

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents of the attribute data.
        """
        return []


class LibyalExtendedAttribute(Attribute):
    """Base extended attribute implementation for libyal extended attributes."""

    _BACKEND_NAME = "libyal"

    def __init__(self, extended_attribute):
        """Initializes an extended attribute.

        Args:
          extended_attribute (object): libyal extended attribute object.

        Raises:
          BackEndError: if the extended attribute is missing.
        """
        if not extended_attribute:
            raise errors.BackEndError(
                f"Missing {self._BACKEND_NAME:s} extended attribute."
            )

        super().__init__()
        self._extended_attribute = extended_attribute

    @property
    def name(self):
        """str: name."""
        return self._extended_attribute.name

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents of the attribute data.
        """
        return extent.GetExtentsFromLibyalObject(self._extended_attribute)

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    _MAXIMUM_READ_CHUNK_SIZE = 16 * 1024 * 1024

    def read(self, size=None):
        """Reads a byte string from the file input/output (IO) object.

        The function will read a byte string of the specified size or
        all of the remaining data if no size was specified.

        Args:
          size (Optional[int]): number of bytes to read, where None is all
              remaining data.

        Returns:
          bytes: data read.

        Raises:
          OSError: if the read failed.
        """
        if size == 0:
            return b""

        original_offset = self.get_offset()
        remaining_size = max(0, self.get_size() - original_offset)
        if remaining_size == 0:
            return b""

        if size is None or size < 0 or size > remaining_size:
            size = remaining_size

        if size <= self._MAXIMUM_READ_CHUNK_SIZE:
            return self._extended_attribute.read_buffer(size)

        data_chunks = []
        remaining = size
        try:
            while remaining > 0:
                chunk_size = min(remaining, self._MAXIMUM_READ_CHUNK_SIZE)
                chunk = self._extended_attribute.read_buffer(chunk_size)
                if not chunk:
                    break
                data_chunks.append(chunk)
                remaining -= len(chunk)
        except OSError:
            try:
                self._extended_attribute.seek_offset(original_offset, os.SEEK_SET)
            except (OSError, OverflowError, ValueError):
                pass
            raise

        return b"".join(data_chunks)

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file input/output (IO) object.

        Args:
          offset (int): offset to seek.
          whence (Optional[int]): value that indicates whether offset is an
              absolute or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        try:
            self._extended_attribute.seek_offset(offset, whence)
        except OverflowError as exception:
            raise OSError(exception)

    # get_offset() is preferred above tell() by the libbfio layer used in libyal.
    def get_offset(self):
        """Retrieves the current offset into the file input/output (IO) object.

        Returns:
          int: current offset into the file input/output (IO) object.
        """
        return self._extended_attribute.get_offset()

    # Pythonesque alias for get_offset().
    def tell(self):
        """Retrieves the current offset into the file input/output (IO) object."""
        return self.get_offset()

    def get_size(self):
        """Retrieves the size of the file input/output (IO) object.

        Returns:
          int: size of the file input/output (IO) object.
        """
        return self._extended_attribute.get_size()

    def seekable(self):
        """Determines if a file input/output (IO) object is seekable.

        Returns:
          bool: True since a file IO object provides a seek method.
        """
        return True


class StatAttribute:
    """Attribute that represents a POSIX stat.

    Attributes:
      device_number (tuple[int, int]): major and minor device number (if block or
          character device file), derived from st_rdev.
      group_identifier (int): group identifier (GID), equivalent to st_gid.
      inode_number (int): number of the corresponding inode, equivalent to st_ino.
      mode (int): permission mode bits, equivalent to stat.S_IMODE(st_mode).
      number_of_links (int): number of hard links, equivalent to st_nlink.
      owner_identifier (int): user identifier (UID) of the owner, equivalent to
          st_uid.
      size (int): size, in number of bytes, equivalent to st_size.
      type (str): file type, value derived from st_mode >> 12.
    """

    TYPE_BLOCK_DEVICE = definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE
    TYPE_CHARACTER_DEVICE = definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE
    TYPE_DEVICE = definitions.FILE_ENTRY_TYPE_DEVICE
    TYPE_DIRECTORY = definitions.FILE_ENTRY_TYPE_DIRECTORY
    TYPE_FILE = definitions.FILE_ENTRY_TYPE_FILE
    TYPE_LINK = definitions.FILE_ENTRY_TYPE_LINK
    TYPE_SOCKET = definitions.FILE_ENTRY_TYPE_SOCKET
    TYPE_PIPE = definitions.FILE_ENTRY_TYPE_PIPE
    TYPE_WHITEOUT = definitions.FILE_ENTRY_TYPE_WHITEOUT

    def __init__(self):
        """Initializes an attribute."""
        super().__init__()
        self.device_number = None
        self.group_identifier = None
        self.inode_number = None
        self.mode = None
        self.number_of_links = None
        self.owner_identifier = None
        self.size = None
        self.type = None

        # TODO: consider adding st_dev, st_blksize or st_blocks.
