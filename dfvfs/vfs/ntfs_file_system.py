"""The NTFS file system implementation."""

from dfdatetime import filetime as dfdatetime_filetime

import pyfsntfs

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import ntfs_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import extent
from dfvfs.vfs import file_system
from dfvfs.vfs import ntfs_file_entry


class NTFSFileSystem(file_system.FileSystem):
    """File system that uses pyfsntfs."""

    MFT_ENTRY_VOLUME = 3
    MFT_ENTRY_ROOT_DIRECTORY = 5

    LOCATION_ROOT = "\\"
    PATH_SEPARATOR = "\\"

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_NTFS

    _MAXIMUM_MFT_ENTRY = 0x7FFFFFFF

    _METADATA_FILE_LOCATIONS = (
        "\\$MFT",
        "\\$MFTMirr",
        "\\$LogFile",
        "\\$Bitmap",
        "\\$Boot",
        "\\$AttrDef",
        "\\$UpCase",
    )

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._file_object = None
        self._fsntfs_volume = None

    def _Close(self):
        """Closes the file system object.

        Raises:
          OSError: if the close failed.
        """
        if self._fsntfs_volume is not None:
            self._fsntfs_volume.close()
            self._fsntfs_volume = None
        self._file_object = None

    def _Open(self, mode="rb"):
        """Opens the file system object defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system object could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

        fsntfs_volume = pyfsntfs.volume()
        fsntfs_volume.open_file_object(file_object)

        self._file_object = file_object
        self._fsntfs_volume = fsntfs_volume

    def _GetVolumeFileEntry(self):
        """Retrieves the $Volume MFT entry.

        Returns:
          pyfsntfs.file_entry: $Volume file entry or None if not available.
        """
        if self._fsntfs_volume is None:
            return None

        try:
            return self._fsntfs_volume.get_file_entry(self.MFT_ENTRY_VOLUME)
        except OSError:
            return None

    @property
    def creation_time(self):
        """dfdatetime.DateTimeValues: creation time or None if not available."""
        # $VOLUME_INFORMATION and $VOLUME_NAME carry no timestamps; derive
        # volume timestamps from $Volume's $STANDARD_INFORMATION attribute.
        volume_file_entry = self._GetVolumeFileEntry()
        if volume_file_entry is None:
            return None
        return self._GetVolumeDateTimeValue(
            volume_file_entry.get_creation_time_as_integer,
            dfdatetime_filetime.Filetime,
        )

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        volume_file_entry = self._GetVolumeFileEntry()
        if volume_file_entry is None:
            return None
        return self._GetVolumeDateTimeValue(
            volume_file_entry.get_modification_time_as_integer,
            dfdatetime_filetime.Filetime,
        )

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.

        Raises:
          BackEndError: if the file entry cannot be opened.
        """
        # Opening a file by MFT entry is faster than opening a file by location.
        # However we need the index of the corresponding $FILE_NAME MFT attribute.
        fsntfs_file_entry = None
        location = getattr(path_spec, "location", None)
        mft_attribute = getattr(path_spec, "mft_attribute", None)
        mft_entry = getattr(path_spec, "mft_entry", None)

        if mft_attribute is not None and not self._IsValidIdentifier(
            mft_attribute, self._MAXIMUM_MFT_ENTRY
        ):
            return False

        try:
            if mft_attribute is not None and mft_entry is not None:
                if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                    return False
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)
            elif location is not None:
                if not self._IsValidLocation(location):
                    return False
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry_by_path(location)
            elif mft_entry is not None:
                if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                    return False
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)

        except OSError as exception:
            raise errors.BackEndError(exception)

        if fsntfs_file_entry is None:
            return False

        if mft_attribute is not None:
            number_of_attributes = getattr(
                fsntfs_file_entry, "number_of_attributes", None
            )
            if (
                number_of_attributes is not None
                and mft_attribute >= number_of_attributes
            ):
                return False

        return True

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          NTFSFileEntry: file entry or None if not available.

        Raises:
          BackEndError: if the file entry cannot be opened.
        """
        # Opening a file by MFT entry is faster than opening a file by location.
        # However we need the index of the corresponding $FILE_NAME MFT attribute.
        fsntfs_file_entry = None
        location = getattr(path_spec, "location", None)
        mft_attribute = getattr(path_spec, "mft_attribute", None)
        mft_entry = getattr(path_spec, "mft_entry", None)

        if mft_attribute is not None and not self._IsValidIdentifier(
            mft_attribute, self._MAXIMUM_MFT_ENTRY
        ):
            return None

        if mft_attribute is not None and mft_entry is not None:
            if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                return None
            is_root = mft_entry == self.MFT_ENTRY_ROOT_DIRECTORY
        elif location is not None:
            if not self._IsValidLocation(location):
                return None
            is_root = location == self.LOCATION_ROOT
        elif mft_entry is not None:
            if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                return None
            is_root = mft_entry == self.MFT_ENTRY_ROOT_DIRECTORY
        else:
            is_root = False

        if is_root:
            try:
                fsntfs_file_entry = self._fsntfs_volume.get_root_directory()
            except OSError as exception:
                raise errors.BackEndError(exception)

            if fsntfs_file_entry is None:
                return None

            if mft_attribute is not None:
                number_of_attributes = getattr(
                    fsntfs_file_entry, "number_of_attributes", None
                )
                if (
                    number_of_attributes is not None
                    and mft_attribute >= number_of_attributes
                ):
                    return None

            return ntfs_file_entry.NTFSFileEntry(
                self._resolver_context,
                self,
                path_spec,
                fsntfs_file_entry=fsntfs_file_entry,
                is_root=True,
            )

        try:
            if mft_attribute is not None and mft_entry is not None:
                if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                    return None
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)
            elif location is not None:
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry_by_path(location)
            elif mft_entry is not None:
                if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                    return None
                fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)

        except OSError as exception:
            raise errors.BackEndError(exception)

        if fsntfs_file_entry is None:
            return None

        if mft_attribute is not None:
            number_of_attributes = getattr(
                fsntfs_file_entry, "number_of_attributes", None
            )
            if (
                number_of_attributes is not None
                and mft_attribute >= number_of_attributes
            ):
                return None

        return ntfs_file_entry.NTFSFileEntry(
            self._resolver_context, self, path_spec, fsntfs_file_entry=fsntfs_file_entry
        )

    def GetNTFSFileEntryByPathSpec(self, path_spec):
        """Retrieves the NTFS file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          pyfsntfs.file_entry: NTFS file entry.

        Raises:
          PathSpecError: if the path specification is missing location and
              MFT entry.
        """
        # Opening a file by MFT entry is faster than opening a file by location.
        # However we need the index of the corresponding $FILE_NAME MFT attribute.
        location = getattr(path_spec, "location", None)
        mft_attribute = getattr(path_spec, "mft_attribute", None)
        mft_entry = getattr(path_spec, "mft_entry", None)

        if mft_attribute is not None and not self._IsValidIdentifier(
            mft_attribute, self._MAXIMUM_MFT_ENTRY
        ):
            return None

        if mft_attribute is not None and mft_entry is not None:
            if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                return None
            fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)
        elif location is not None:
            if not self._IsValidLocation(location):
                return None
            fsntfs_file_entry = self._fsntfs_volume.get_file_entry_by_path(location)
        elif mft_entry is not None:
            if not self._IsValidIdentifier(mft_entry, self._MAXIMUM_MFT_ENTRY):
                return None
            fsntfs_file_entry = self._fsntfs_volume.get_file_entry(mft_entry)
        else:
            raise errors.PathSpecError(
                "Path specification missing location and MFT entry."
            )

        if fsntfs_file_entry is not None and mft_attribute is not None:
            number_of_attributes = getattr(
                fsntfs_file_entry, "number_of_attributes", None
            )
            if (
                number_of_attributes is not None
                and mft_attribute >= number_of_attributes
            ):
                return None

        return fsntfs_file_entry

    def GetMetadataExtents(self):
        """Retrieves the file system metadata extents.

        Returns:
          list[Extent]: file system metadata extents.
        """
        extents = []
        for location in self._METADATA_FILE_LOCATIONS:
            path_spec = ntfs_path_spec.NTFSPathSpec(
                location=location, parent=self._path_spec.parent
            )
            file_entry = self.GetFileEntryByPathSpec(path_spec)
            if not file_entry:
                continue

            for file_extent in file_entry.GetExtents():
                extent_type = (
                    definitions.EXTENT_TYPE_FILE_SYSTEM_METADATA
                    if file_extent.extent_type == definitions.EXTENT_TYPE_DATA
                    else file_extent.extent_type
                )
                extents.append(
                    extent.Extent(
                        extent_type=extent_type,
                        offset=file_extent.offset,
                        size=file_extent.size,
                    )
                )

        return extents

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          NTFSFileEntry: file entry.
        """
        path_spec = ntfs_path_spec.NTFSPathSpec(
            location=self.LOCATION_ROOT,
            mft_entry=self.MFT_ENTRY_ROOT_DIRECTORY,
            parent=self._path_spec.parent,
        )
        return self.GetFileEntryByPathSpec(path_spec)
