"""The file object file input/output (IO) object implementation."""

import abc
import copy
import os

from dfvfs.file_io import file_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import image_helper
from dfvfs.resolver import resolver


class FileObjectIO(file_io.FileIO):
    """Base class for file object-based file input/output (IO) object."""

    # pylint: disable=redundant-returns-doc

    _CLOSE_FILE_OBJECT = True
    _MAXIMUM_READ_CHUNK_SIZE = 16 * 1024 * 1024
    _SIZE_ATTRIBUTE_NAME = None
    _SIZE_METHOD_NAME = None

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_object = None
        self._size = None

    def _Close(self):
        """Closes the file-like object."""
        if self._CLOSE_FILE_OBJECT and self._file_object is not None:
            self._file_object.close()
        self._file_object = None

    def _Open(self):
        """Opens the file-like object defined by path specification.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        self._file_object = self._OpenFileObject(self._path_spec)
        if not self._file_object:
            raise OSError("Unable to open missing file-like object.")

    # pylint: disable=redundant-returns-doc
    @abc.abstractmethod
    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileIO: a file-like object.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """

    # Note: that the following functions do not follow the style guide
    # because they are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, size=None):
        """Reads a byte string from the file-like object at the current offset.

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
        if not self._is_open:
            raise OSError("Not opened.")

        if size == 0:
            return b""

        if size is None or size < 0:
            file_size = self.get_size()
            if file_size is None:
                raise OSError("Unable to determine file size.")
            remaining_size = file_size - self.get_offset()
            if remaining_size <= 0:
                return b""
            size = remaining_size

        # Chunk large reads so libyal C bindings (which cap single reads at
        # 32-bit INT_MAX) do not raise OverflowError or ValueError on >2 GiB
        # files or disk images.
        if size > self._MAXIMUM_READ_CHUNK_SIZE:
            data_parts = []
            remaining = size
            while remaining > 0:
                chunk_size = min(remaining, self._MAXIMUM_READ_CHUNK_SIZE)
                chunk = self._file_object.read(chunk_size)
                if not chunk:
                    break
                data_parts.append(chunk)
                remaining -= len(chunk)
            return b"".join(data_parts)

        # Do not pass the size argument as a keyword argument since it breaks
        # some file-like object implementations.
        return self._file_object.read(size)

    def seek(self, offset, whence=os.SEEK_SET):
        """Seeks to an offset within the file-like object.

        Args:
          offset (int): offset to seek to.
          whence (Optional(int)): value that indicates whether offset is an absolute
              or relative position within the file.

        Raises:
          OSError: if the seek failed.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        try:
            self._file_object.seek(offset, whence)
        except (OverflowError, ValueError) as exception:
            raise OSError(exception)

    def get_offset(self):
        """Retrieves the current offset into the file-like object.

        Returns:
          int: current offset into the file-like object.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if not hasattr(self._file_object, "get_offset"):
            return self._file_object.tell()
        return self._file_object.get_offset()

    def get_size(self):
        """Retrieves the size of the file-like object.

        Returns:
          int: size of the file-like object data.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        if self._SIZE_METHOD_NAME is not None:
            return getattr(self._file_object, self._SIZE_METHOD_NAME)()

        if self._SIZE_ATTRIBUTE_NAME is not None:
            return getattr(self._file_object, self._SIZE_ATTRIBUTE_NAME)

        if not hasattr(self._file_object, "get_size"):
            if self._size is None:
                current_offset = self.get_offset()
                self.seek(0, os.SEEK_END)
                self._size = self.get_offset()
                self.seek(current_offset, os.SEEK_SET)
            return self._size

        return self._file_object.get_size()


class FileEntryFileObjectIO(FileObjectIO):
    """Base class for libyal file-entry-backed file input/output (IO) objects."""

    _CLOSE_FILE_OBJECT = False
    _FILE_ENTRY_METHOD_NAME = ""
    _FILE_SYSTEM_NAME = ""

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_system = None

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._file_system = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: native libyal file entry object.

        Raises:
          AccessError: if the access to open the file was denied.
          NotSupported: if a data stream, like the resource or named fork, is
              requested to be opened.
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        data_stream = getattr(path_spec, "data_stream", None)
        if data_stream:
            raise errors.NotSupported(
                f"Open data stream: {data_stream:s} not supported."
            )

        self._file_system = resolver.Resolver.OpenFileSystem(
            path_spec, resolver_context=self._resolver_context
        )
        file_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        if not file_entry:
            raise OSError("Unable to open file entry.")

        if not file_entry.IsFile():
            raise OSError("Not a regular file.")

        native_file_entry = getattr(file_entry, self._FILE_ENTRY_METHOD_NAME)()
        if not native_file_entry:
            raise OSError(f"Unable to open {self._FILE_SYSTEM_NAME:s} file entry.")

        return native_file_entry


class EncryptedVolumeFileObjectIO(FileObjectIO):
    """Base class for libyal encrypted volume file input/output (IO) objects."""

    _OPEN_VOLUME_FUNCTION = None
    _VOLUME_CLASS = None

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: encrypted volume file-like object.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            path_spec.parent, resolver_context=self._resolver_context
        )
        # pylint: disable=not-callable
        volume = self._VOLUME_CLASS()
        self._OPEN_VOLUME_FUNCTION(
            volume, path_spec, file_object, resolver.Resolver.key_chain
        )
        return volume

    @property
    def is_locked(self):
        """bool: True if the volume is locked.

        Raises:
          OSError: if the file-like object has not been opened.
        """
        if not self._is_open:
            raise OSError("Not opened.")

        return self._file_object.is_locked()


class SegmentedImageFileObjectIO(FileObjectIO):
    """Base class for split/segmented storage media image file IO objects."""

    _GLOB_PATH_SPEC_FUNCTION = None
    _HANDLE_CLASS = None
    _NATIVE_GLOB_FUNCTION = None
    _SIZE_METHOD_NAME = "get_media_size"

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_objects = []

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()
        self._file_objects = []

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: native image handle or None.

        Raises:
          PathSpecError: if the path specification is invalid.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        parent_path_spec = path_spec.parent
        if parent_path_spec.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            parent_path_spec = resolver.Resolver.ResolveMountPoint(
                parent_path_spec,
                resolver_context=self._resolver_context,
                preserve_os_mount=True,
            )
            path_spec = copy.copy(path_spec)
            path_spec.parent = parent_path_spec

        parent_location = getattr(parent_path_spec, "location", None)
        if (
            parent_location
            and parent_path_spec.type_indicator == definitions.TYPE_INDICATOR_OS
            and not parent_path_spec.HasParent()
        ):
            if not isinstance(parent_location, str) or "\x00" in parent_location:
                raise errors.PathSpecError(
                    "Invalid parent path specification location."
                )
            # pylint: disable=not-callable
            segment_file_paths = self._NATIVE_GLOB_FUNCTION(parent_location)
            image_handle = self._HANDLE_CLASS()
            image_handle.open(segment_file_paths)
            return image_handle

        file_system = resolver.Resolver.OpenFileSystem(
            parent_path_spec, resolver_context=self._resolver_context
        )
        # pylint: disable=not-callable
        segment_file_path_specs = self._GLOB_PATH_SPEC_FUNCTION(file_system, path_spec)
        if not segment_file_path_specs:
            return None

        file_objects = []
        for segment_file_path_spec in segment_file_path_specs:
            file_object = resolver.Resolver.OpenFileObject(
                segment_file_path_spec, resolver_context=self._resolver_context
            )
            file_objects.append(file_object)

        # pylint: disable=not-callable
        image_handle = self._HANDLE_CLASS()
        image_handle.open_file_objects(file_objects)
        self._file_objects = file_objects
        return image_handle


class DifferentialImageFileObjectIO(FileObjectIO):
    """Base class for differential disk image file IO objects with parent chains."""

    # Maximum number of parent images in a chain of differential images.
    _MAXIMUM_PARENT_DEPTH = 32
    _PARENT_FILENAME_ERROR = "Unsupported parent image filename."
    _SIZE_METHOD_NAME = "get_media_size"

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._parent_files = []
        self._sub_file_objects = []

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()

        for parent_file in self._parent_files:
            parent_file.close()

        self._parent_files = []
        self._sub_file_objects = []

    def _GetParentFilename(self, native_file):
        """Retrieves the sanitized filename of the parent image.

        Args:
          native_file (object): native image file object.

        Returns:
          str: sanitized filename of the parent image.

        Raises:
          OSError: if the parent filename is not supported.
        """
        return image_helper.SanitizeImageFilename(
            self._GetRawParentFilename(native_file),
            error_message=self._PARENT_FILENAME_ERROR,
        )

    @abc.abstractmethod
    def _GetRawParentFilename(self, native_file):
        """Retrieves the raw parent filename from a native image file object.

        Args:
          native_file (object): native image file object.

        Returns:
          str: raw parent filename.
        """

    @abc.abstractmethod
    def _HasParentImage(self, native_file):
        """Determines if a native image file object references a parent image.

        Args:
          native_file (object): native image file object.

        Returns:
          bool: True if the image has a parent image.
        """

    @abc.abstractmethod
    def _NewNativeFile(self):
        """Creates a new native image file object.

        Returns:
          object: native image file object.
        """

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          object: native image file object.

        Raises:
          AccessError: if the access to open the file was denied.
          BackEndError: if a parent file object cannot be opened.
          OSError: if the image or its parent chain cannot be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        parent_path_spec = path_spec.parent
        if parent_path_spec.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            parent_path_spec = resolver.Resolver.ResolveMountPoint(
                parent_path_spec,
                resolver_context=self._resolver_context,
                preserve_os_mount=True,
            )

        file_object = resolver.Resolver.OpenFileObject(
            parent_path_spec, resolver_context=self._resolver_context
        )
        native_file = self._NewNativeFile()
        native_file.open_file_object(file_object)

        if self._HasParentImage(native_file):
            succeeded = False
            try:
                file_system = resolver.Resolver.OpenFileSystem(
                    parent_path_spec, resolver_context=self._resolver_context
                )
                location = getattr(parent_path_spec, "location", None)
                visited_locations = {location} if location else set()

                self._OpenParentFile(
                    file_system,
                    parent_path_spec,
                    native_file,
                    depth=1,
                    visited_locations=visited_locations,
                )
                succeeded = True
            finally:
                if not succeeded:
                    native_file.close()
                    for parent_file in self._parent_files:
                        parent_file.close()

                    self._parent_files = []
                    self._sub_file_objects = []

        self._sub_file_objects.append(file_object)
        return native_file

    def _OpenParentFile(
        self, file_system, path_spec, native_file, depth=1, visited_locations=None
    ):
        """Opens the parent image chain.

        Args:
          file_system (FileSystem): file system of the image file.
          path_spec (PathSpec): path specification of the image file.
          native_file (object): native image file object.
          depth (Optional[int]): depth of the parent image in the chain.
          visited_locations (Optional[set[str]]): locations already visited in
              the parent image chain.

        Raises:
          OSError: if the parent image chain exceeds the maximum depth, contains
              a cycle, or has an unsupported parent filename.
          PathSpecError: if the path specification is incorrect.
        """
        if depth > self._MAXIMUM_PARENT_DEPTH:
            raise OSError("Parent image chain exceeds maximum depth.")

        location = getattr(path_spec, "location", None)
        if not location:
            raise errors.PathSpecError(
                "Unsupported path specification without location."
            )

        if visited_locations is None:
            visited_locations = {location}

        parent_filename = self._GetParentFilename(native_file)
        parent_file_path_spec = image_helper.NewSiblingPathSpec(
            file_system, path_spec, sibling_filename=parent_filename
        )
        parent_file_location = parent_file_path_spec.location

        if parent_file_location in visited_locations:
            raise OSError("Cycle detected in parent image chain.")

        if not file_system.FileEntryExistsByPathSpec(parent_file_path_spec):
            return

        file_object = resolver.Resolver.OpenFileObject(
            parent_file_path_spec, resolver_context=self._resolver_context
        )

        parent_native_file = self._NewNativeFile()
        parent_native_file.open_file_object(file_object)

        self._parent_files.append(parent_native_file)
        self._sub_file_objects.append(file_object)
        visited_locations.add(parent_file_location)

        if self._HasParentImage(parent_native_file):
            self._OpenParentFile(
                file_system,
                parent_file_path_spec,
                parent_native_file,
                depth=depth + 1,
                visited_locations=visited_locations,
            )

        native_file.set_parent(parent_native_file)
