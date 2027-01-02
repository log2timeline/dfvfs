"""The FAT file system implementation."""

import collections

import pyfsfat

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import fat_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import fat_file_entry
from dfvfs.vfs import file_system


class FATFileSystem(file_system.FileSystem):
    """File system that uses pyfsfat."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_FAT

    LOCATION_ROOT = "\\"
    PATH_SEPARATOR = "\\"

    _MAXIMUM_IDENTIFIER = 0xFFFFFFFFFFFFFFFF

    # Maximum number of entries of a directory of which the names are cached, which
    # is the maximum of a FAT-32 directory. An exFAT directory can be larger.
    _MAXIMUM_CACHED_DIRECTORY_ENTRIES = 65536

    # Maximum number of directories of which the names are cached.
    _MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES = 16

    def __init__(self, resolver_context, path_spec):
        """Initializes an FAT file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._directories_cache = collections.OrderedDict()
        self._file_object = None
        self._fsfat_volume = None
        self._root_directory_identifier = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._directories_cache = collections.OrderedDict()
        if self._fsfat_volume is not None:
            self._fsfat_volume.close()
            self._fsfat_volume = None
        self._file_object = None

    def _GetDirectoryByLocation(self, location):
        """Retrieves a directory and the indexes of its sub file entries.

        Args:
          location (str): location of the directory, without empty path segments.

        Returns:
          tuple[pyfsfat.file_entry, dict[str, int]]: FAT file entry of the directory
              and indexes of the sub file entries per name, or None if the directory
              is not available. The FAT file entry is None and the indexes are empty
              if the directory has too many sub file entries.
        """
        # Determine which directories in the path are not cached.
        locations = []
        while location not in self._directories_cache:
            locations.append(location)
            if location == self.LOCATION_ROOT:
                break
            parent_location, _, _ = location.rpartition(self.PATH_SEPARATOR)
            location = parent_location or self.LOCATION_ROOT

        directory = self._directories_cache.get(location)
        if directory:
            self._directories_cache.move_to_end(location)

        while locations:
            location = locations.pop()
            if directory:
                fsfat_file_entry = self._GetSubFileEntryByLocation(directory, location)
            else:
                fsfat_file_entry = self._fsfat_volume.get_file_entry_by_path(location)

            if fsfat_file_entry is None:
                return None

            file_attribute_flags = fsfat_file_entry.file_attribute_flags
            if file_attribute_flags is not None and not (
                file_attribute_flags & pyfsfat.file_attribute_flags.DIRECTORY
            ):
                return None

            directory = self._ReadDirectory(location, fsfat_file_entry)

        return directory

    def _GetFATFileEntryByLocation(self, location):
        """Retrieves the FAT file entry for a location.

        Note that pyfsfat reads all of the directories in the path every time
        a file entry is opened by path, hence the directories are cached.

        Args:
          location (str): location.

        Returns:
          pyfsfat.file_entry: FAT file entry or None if not available.
        """
        parent_location, _, name = location.rpartition(self.PATH_SEPARATOR)
        # Note that a location with an empty path segment is not supported.
        if (
            not name
            or not location.startswith(self.PATH_SEPARATOR)
            or self.PATH_SEPARATOR * 2 in location
        ):
            return self._fsfat_volume.get_file_entry_by_path(location)

        directory = self._GetDirectoryByLocation(parent_location or self.LOCATION_ROOT)
        if directory is None:
            return None

        return self._GetSubFileEntryByLocation(directory, location)

    def _GetSubFileEntryByLocation(self, directory, location):
        """Retrieves the FAT file entry of a sub file entry of a directory.

        Args:
          directory (tuple[pyfsfat.file_entry, dict[str, int]]): FAT file entry of
              the directory and indexes of the sub file entries per name, as returned
              by _GetDirectoryByLocation.
          location (str): location of the sub file entry.

        Returns:
          pyfsfat.file_entry: FAT file entry or None if not available.
        """
        fsfat_file_entry, sub_file_entry_indexes = directory
        _, _, name = location.rpartition(self.PATH_SEPARATOR)

        sub_file_entry_index = sub_file_entry_indexes.get(name)
        if sub_file_entry_index is not None:
            return fsfat_file_entry.get_sub_file_entry(sub_file_entry_index)

        # The location can differ in case or contain a short file name.
        return self._fsfat_volume.get_file_entry_by_path(location)

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode.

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

        fsfat_volume = pyfsfat.volume()
        fsfat_volume.open_file_object(file_object)
        succeeded = False
        try:
            fsfat_root_directory = fsfat_volume.get_root_directory()
            succeeded = True
        finally:
            if not succeeded:
                fsfat_volume.close()

        self._file_object = file_object
        self._fsfat_volume = fsfat_volume
        if fsfat_root_directory is not None:
            self._root_directory_identifier = fsfat_root_directory.identifier

    def _ReadDirectory(self, location, fsfat_file_entry):
        """Reads and caches the names of the sub file entries of a directory.

        Args:
          location (str): location of the directory.
          fsfat_file_entry (pyfsfat.file_entry): FAT file entry of the directory.

        Returns:
          tuple[pyfsfat.file_entry, dict[str, int]]: FAT file entry of the directory
              and indexes of the sub file entries per name. The FAT file entry is None
              and the indexes are empty if the directory has too many sub file
              entries.
        """
        sub_file_entry_indexes = {}

        number_of_sub_file_entries = fsfat_file_entry.number_of_sub_file_entries
        if number_of_sub_file_entries > self._MAXIMUM_CACHED_DIRECTORY_ENTRIES:
            # Note that the FAT file entry keeps all of its sub file entries in memory.
            fsfat_file_entry = None
            number_of_sub_file_entries = 0

        for index in range(number_of_sub_file_entries):
            try:
                sub_file_entry = fsfat_file_entry.get_sub_file_entry(index)
                sub_file_entry_indexes.setdefault(sub_file_entry.name, index)
            except OSError:
                # A file entry that cannot be read must not prevent access to the
                # other file entries in the directory.
                continue

        if len(self._directories_cache) >= self._MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES:
            self._directories_cache.popitem(last=False)

        directory = (fsfat_file_entry, sub_file_entry_indexes)
        self._directories_cache[location] = directory
        return directory

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.

        Raises:
          BackEndError: if the file entry cannot be opened.
        """
        # Opening a file by identifier is faster than opening a file by location,
        # but does not preserve the VFAT long file name.
        fsfat_file_entry = None
        location = getattr(path_spec, "location", None)
        identifier = getattr(path_spec, "identifier", None)

        try:
            if location is not None:
                if not self._IsValidLocation(location):
                    return False
                fsfat_file_entry = self._GetFATFileEntryByLocation(location)
            elif identifier is not None:
                if not self._IsValidIdentifier(identifier, self._MAXIMUM_IDENTIFIER):
                    return False
                fsfat_file_entry = self._fsfat_volume.get_file_entry_by_identifier(
                    identifier
                )

        except OSError as exception:
            raise errors.BackEndError(exception)

        return fsfat_file_entry is not None

    def GetFATFileEntryByPathSpec(self, path_spec):
        """Retrieves the FAT file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          pyfsfat.file_entry: file entry.

        Raises:
          PathSpecError: if the path specification is missing location and
              identifier.
        """
        # Opening a file by identifier is faster than opening a file by location,
        # but does not preserve the VFAT long file name.
        location = getattr(path_spec, "location", None)
        identifier = getattr(path_spec, "identifier", None)

        if location is not None:
            if not self._IsValidLocation(location):
                return None
            fsfat_file_entry = self._GetFATFileEntryByLocation(location)
        elif identifier is not None:
            if not self._IsValidIdentifier(identifier, self._MAXIMUM_IDENTIFIER):
                return None
            fsfat_file_entry = self._fsfat_volume.get_file_entry_by_identifier(
                identifier
            )
        else:
            raise errors.PathSpecError(
                "Path specification missing location and identifier."
            )

        return fsfat_file_entry

    def GetFATVolume(self):
        """Retrieves the FAT volume.

        Returns:
          pyfsfat.volume: a FAT volume.
        """
        return self._fsfat_volume

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FATFileEntry: file entry or None if not available.

        Raises:
          BackEndError: if the file entry cannot be opened.
        """
        # Opening a file by identifier is faster than opening a file by location,
        # but does not preserve the VFAT long file name.
        fsfat_file_entry = None
        location = getattr(path_spec, "location", None)
        identifier = getattr(path_spec, "identifier", None)

        if location is not None:
            if not self._IsValidLocation(location):
                return None
            is_root = location == self.LOCATION_ROOT
        elif identifier is not None:
            if not self._IsValidIdentifier(identifier, self._MAXIMUM_IDENTIFIER):
                return None
            is_root = identifier == self._root_directory_identifier
        else:
            is_root = False

        if is_root:
            try:
                fsfat_file_entry = self._fsfat_volume.get_root_directory()
            except OSError as exception:
                raise errors.BackEndError(exception)

            if fsfat_file_entry is None:
                return None

            return fat_file_entry.FATFileEntry(
                self._resolver_context,
                self,
                path_spec,
                fsfat_file_entry=fsfat_file_entry,
                is_root=True,
            )

        try:
            if location is not None:
                fsfat_file_entry = self._GetFATFileEntryByLocation(location)
            elif identifier is not None:
                if not self._IsValidIdentifier(identifier, self._MAXIMUM_IDENTIFIER):
                    return None
                fsfat_file_entry = self._fsfat_volume.get_file_entry_by_identifier(
                    identifier
                )

        except OSError as exception:
            raise errors.BackEndError(exception)

        if fsfat_file_entry is None:
            return None

        return fat_file_entry.FATFileEntry(
            self._resolver_context, self, path_spec, fsfat_file_entry=fsfat_file_entry
        )

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FATFileEntry: file entry.
        """
        path_spec = fat_path_spec.FATPathSpec(
            location=self.LOCATION_ROOT,
            identifier=self._root_directory_identifier,
            parent=self._path_spec.parent,
        )
        return self.GetFileEntryByPathSpec(path_spec)
