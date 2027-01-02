"""The Virtual File System (VFS) directory interface."""


class Directory:
    """Directory interface.

    Attributes:
      path_spec (PathSpec): path specification of the directory.
    """

    def __init__(self, file_system, path_spec):
        """Initializes a directory.

        Args:
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
        """
        super().__init__()
        self._file_system = file_system
        self.path_spec = path_spec

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Returns:
          generator[PathSpec]: path specification generator.
        """
        return iter(())

    @property
    def entries(self):
        """Retrieves directory entries.

        Returns:
          generator[PathSpec]: path specifications of the directory entries.
        """
        return self._EntriesGenerator()


class SubFileEntryDirectory(Directory):
    """Directory backed by a native file entry exposing sub_file_entries."""

    _IDENTIFIER_ATTRIBUTE = None
    _PATH_SPEC_CLASS = None
    _PATH_SPEC_IDENTIFIER_ARGUMENT = None

    def __init__(self, file_system, path_spec, native_file_entry):
        """Initializes a directory.

        Args:
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          native_file_entry (object): native file entry exposing
              sub_file_entries.
        """
        super().__init__(file_system, path_spec)
        self._native_file_entry = native_file_entry

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          PathSpec: path specification.
        """
        for path_spec, _ in self.GetEntriesWithFileEntries():
            yield path_spec

    def GetEntriesWithFileEntries(self):
        """Retrieves directory entries paired with their native file entries.

        Yields:
          tuple[PathSpec, object]: path specification and native file entry.
        """
        location = getattr(self.path_spec, "location", None)

        for sub_file_entry in self._native_file_entry.sub_file_entries:
            directory_entry = sub_file_entry.name
            if not directory_entry:
                continue

            identifier = getattr(sub_file_entry, self._IDENTIFIER_ATTRIBUTE)
            if location is None and identifier is not None:
                directory_entry = None
            elif not location or location == self._file_system.PATH_SEPARATOR:
                directory_entry = self._file_system.JoinPath([directory_entry])
            else:
                directory_entry = self._file_system.JoinPath(
                    [location, directory_entry]
                )

            kwargs = {
                self._PATH_SPEC_IDENTIFIER_ARGUMENT: identifier,
                "location": directory_entry,
                "parent": self.path_spec.parent,
            }
            # pylint: disable=not-callable
            yield self._PATH_SPEC_CLASS(**kwargs), sub_file_entry

    def GetNumberOfEntries(self):
        """Retrieves the number of directory entries without building path specs.

        Returns:
          int: number of directory entries.
        """
        return sum(
            1
            for sub_file_entry in self._native_file_entry.sub_file_entries
            if sub_file_entry.name
        )


class ArchiveDirectory(Directory):
    """Base class for indexed archive directories (CPIO, TAR, ZIP)."""

    _PATH_SPEC_CLASS = None

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          PathSpec: path specification.
        """
        location = getattr(self.path_spec, "location", None)

        if location and location.startswith(self._file_system.PATH_SEPARATOR):
            get_entry_specs = getattr(self._file_system, "GetDirectoryEntrySpecs", None)
            if callable(get_entry_specs):
                for path_spec_location, archive_path in get_entry_specs(location):
                    kwargs = {
                        "location": path_spec_location,
                        "parent": self.path_spec.parent,
                    }
                    if archive_path is not None:
                        kwargs["archive_path"] = archive_path
                    # pylint: disable=not-callable
                    yield self._PATH_SPEC_CLASS(**kwargs)
                return

            for path_spec_location in self._file_system.GetDirectoryEntries(location):
                # pylint: disable=not-callable
                yield self._PATH_SPEC_CLASS(
                    location=path_spec_location, parent=self.path_spec.parent
                )

    def GetNumberOfEntries(self):
        """Retrieves the number of directory entries in O(1) time.

        Returns:
          int: number of directory entries.
        """
        location = getattr(self.path_spec, "location", None)
        if location and location.startswith(self._file_system.PATH_SEPARATOR):
            get_entry_specs = getattr(self._file_system, "GetDirectoryEntrySpecs", None)
            if callable(get_entry_specs):
                return len(get_entry_specs(location))
            return len(self._file_system.GetDirectoryEntries(location))
        return 0
