"""The Virtual File System (VFS) file system interface."""

import abc


class FileSystem:
    """File system interface."""

    # Note that redundant-returns-doc is broken for pylint 1.7.x for abstract
    # methods
    # pylint: disable=redundant-returns-doc

    LOCATION_ROOT = "/"

    PATH_SEPARATOR = "/"

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.

        Raises:
          ValueError: if a derived file system class does not define a type
              indicator.
        """
        super().__init__()
        self._is_open = False
        self._path_spec = path_spec
        self._resolver_context = resolver_context

        if not getattr(self, "TYPE_INDICATOR", None):
            raise ValueError("Missing type indicator.")

    def __del__(self):
        """Cleans up the file system."""
        if self._is_open:
            self._Close()

    @property
    def type_indicator(self):
        """str: type indicator."""
        # pylint: disable=no-member
        return self.TYPE_INDICATOR

    @abc.abstractmethod
    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """

    @classmethod
    def _IsValidIdentifier(cls, value, maximum_value):
        """Determines if an integer identifier is within valid C-binding bounds.

        Args:
          value (object): identifier value.
          maximum_value (int): maximum inclusive value.

        Returns:
          bool: True if the identifier is a non-boolean int in [0, maximum_value].
        """
        return (
            isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= maximum_value
        )

    @classmethod
    def _IsValidLocation(cls, location):
        """Determines if a location string is safe to pass to C/OS bindings.

        Args:
          location (object): location value.

        Returns:
          bool: True if location is a string without embedded NUL bytes.
        """
        return isinstance(location, str) and "\x00" not in location

    @abc.abstractmethod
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

    def BasenamePath(self, path):
        """Determines the basename of the path.

        Args:
          path (str): path.

        Returns:
          str: basename of the path.
        """
        path = path.rstrip(self.PATH_SEPARATOR)
        _, _, basename = path.rpartition(self.PATH_SEPARATOR)
        return basename

    def DirnamePath(self, path):
        """Determines the directory name of the path.

        The file system root is represented by an empty string.

        Args:
          path (str): path.

        Returns:
          str: directory name of the path or None.
        """
        path = path.rstrip(self.PATH_SEPARATOR)
        if not path:
            return None

        dirname, _, _ = path.rpartition(self.PATH_SEPARATOR)
        return dirname.rstrip(self.PATH_SEPARATOR)

    @abc.abstractmethod
    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          bool: True if the file entry exists.
        """

    def GetDataStreamByPathSpec(self, path_spec):
        """Retrieves a data stream for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          DataStream: a data stream or None if not available.
        """
        file_entry = self.GetFileEntryByPathSpec(path_spec)
        if not file_entry:
            return None

        data_stream_name = getattr(path_spec, "data_stream", None) or ""
        return file_entry.GetDataStream(data_stream_name)

    @abc.abstractmethod
    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          FileEntry: a file entry or None if not available.
        """

    def GetFileObjectByPathSpec(self, path_spec):
        """Retrieves a file-like object for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          FileIO: a file-like object or None if not available.
        """
        file_entry = self.GetFileEntryByPathSpec(path_spec)
        if not file_entry:
            return None

        data_stream_name = getattr(path_spec, "data_stream", None)
        if data_stream_name:
            return file_entry.GetFileObject(data_stream_name=data_stream_name)

        return file_entry.GetFileObject()

    def GetMetadataExtents(self):
        """Retrieves the file system metadata extents.

        Returns:
          list[Extent]: file system metadata extents.
        """
        return []

    def GetPathSegmentAndSuffix(self, base_path, path):
        """Determines the path segment and suffix of the path.

        None is returned if the path does not start with the base path and
        an empty string if the path exactly matches the base path.

        Args:
          base_path (str): base path.
          path (str): path.

        Returns:
          tuple[str, str]: path segment and suffix string.
        """
        if path is None or base_path is None or not path.startswith(base_path):
            return None, None

        path_index = len(base_path)
        if base_path and not base_path.endswith(self.PATH_SEPARATOR):
            if path_index == len(path):
                return "", ""

            if path[path_index] != self.PATH_SEPARATOR:
                return None, None

            path_index += 1

        if path_index == len(path):
            return "", ""

        path_segment, _, suffix = path[path_index:].partition(self.PATH_SEPARATOR)
        return path_segment, suffix

    @abc.abstractmethod
    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FileEntry: a file entry or None if not available.
        """

    def JoinPath(self, path_segments):
        """Joins the path segments into a path.

        Args:
          path_segments (list[str]): path segments, where None and empty path
              segments are ignored.

        Returns:
          str: joined path segments prefixed with the path separator.
        """
        # Fast path for the common case of joining a normalized location and a
        # single name, which does not require splitting and filtering.
        if len(path_segments) == 2:
            location, name = path_segments
            path_separator = self.PATH_SEPARATOR
            if name and path_separator not in name:
                if location == path_separator or not location:
                    return f"{path_separator:s}{name:s}"

                if (
                    location.startswith(path_separator)
                    and not location.endswith(path_separator)
                    and path_separator * 2 not in location
                ):
                    return f"{location:s}{path_separator:s}{name:s}"

        # This is an optimized way to combine the path segments into a single path
        # and combine multiple successive path separators to one.

        # Split all the path segments based on the path (segment) separator and
        # ignore None and empty path segments.
        path_segments = [
            segment.split(self.PATH_SEPARATOR) for segment in path_segments if segment
        ]

        # Flatten the sublists into one list.
        path_segments = [element for sublist in path_segments for element in sublist]

        # Remove empty path segments.
        path_segments = list(filter(None, path_segments))

        return "".join([self.PATH_SEPARATOR, self.PATH_SEPARATOR.join(path_segments)])

    # Note that path_spec is kept as the second argument for backwards
    # compatibility.
    def Open(self, path_spec=None, mode="rb"):
        """Opens the file system object defined by path specification.

        Args:
          path_spec (Optional[PathSpec]): a path specification.
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system object was already opened or the open failed.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification or mode is invalid.
        """
        if self._is_open:
            raise OSError("Already open.")

        if mode != "rb":
            raise ValueError(f"Unsupported mode: {mode:s}.")

        if not self._path_spec:
            self._path_spec = path_spec

        if not self._path_spec:
            raise ValueError("Missing path specification.")

        self._Open(mode=mode)
        self._is_open = True

    def SplitPath(self, path):
        """Splits the path into path segments.

        Args:
          path (str): path.

        Returns:
          list[str]: path segments without the root path segment, which is
              an empty string.
        """
        # Split the path with the path separator and remove empty path segments.
        return list(filter(None, path.split(self.PATH_SEPARATOR)))


# pylint: disable=abstract-method
class ArchiveFileSystem(FileSystem):
    """Base file system for archive formats indexed in memory.

    Attributes:
      encoding (str): file entry name encoding.
    """

    _FILE_ENTRY_CLASS = None
    _FILE_ENTRY_MEMBER_ARGUMENT = ""
    _PATH_SPEC_CLASS = None

    def __init__(self, resolver_context, path_spec, encoding="utf-8"):
        """Initializes an archive file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
          encoding (Optional[str]): file entry name encoding.
        """
        super().__init__(resolver_context, path_spec)
        self._children_by_directory = {}
        self._directory_entry_specs = {}
        self._directory_paths = set()
        self._file_object = None
        self._members_by_archive_path = {}
        self._members_by_path = {}
        self.encoding = encoding

    def _ClearArchiveIndex(self):
        """Clears the in-memory archive index."""
        self._children_by_directory = {}
        self._directory_entry_specs = {}
        self._directory_paths = set()
        self._members_by_archive_path = {}
        self._members_by_path = {}

    def _FinalizeArchiveIndex(
        self,
        children_by_directory,
        directory_paths,
        members_by_path,
        trailing_slash_for_directories=False,
        members_by_archive_path=None,
    ):
        """Finalizes the in-memory archive directory and member lookup maps.

        When a non-directory member and a directory share the same normalized
        path, both '/path' (file) and '/path/' (directory) are emitted in the
        parent directory listing so recursive traversal reaches the subtree.

        Args:
          children_by_directory (dict[str, dict[str, None]]): mapping of parent
              directory paths to ordered child normalized locations.
          directory_paths (set[str]): set of normalized directory paths.
          members_by_path (dict[str, object]): mapping of normalized locations
              to archive member objects.
          trailing_slash_for_directories (Optional[bool]): True if directory
              entries should end with '/'.
          members_by_archive_path (Optional[dict[str, dict[str, object]]]):
              mapping of normalized locations to ordered raw archive path maps.
        """
        separator = self.PATH_SEPARATOR
        finalized_children = {}
        finalized_entry_specs = {}
        for parent_directory, children in children_by_directory.items():
            entries = []
            entry_specs = []
            for child_location in children:
                is_dir = child_location in directory_paths
                if members_by_archive_path is not None:
                    location_members = members_by_archive_path.get(child_location)
                    non_dir_paths = []
                    dir_archive_path = None
                    if location_members:
                        for raw_path, raw_member in location_members.items():
                            if self._IsArchiveMemberDirectory(raw_member):
                                dir_archive_path = raw_path
                            else:
                                non_dir_paths.append(raw_path)

                    if non_dir_paths and is_dir:
                        for raw_path in non_dir_paths:
                            entries.append(child_location)
                            entry_specs.append((child_location, raw_path))
                        dir_location = f"{child_location:s}{separator:s}"
                        entries.append(dir_location)
                        entry_specs.append((dir_location, dir_archive_path))
                    elif is_dir:
                        dir_location = (
                            f"{child_location:s}{separator:s}"
                            if trailing_slash_for_directories
                            else child_location
                        )
                        entries.append(dir_location)
                        entry_specs.append((dir_location, dir_archive_path))
                    else:
                        for raw_path in non_dir_paths:
                            entries.append(child_location)
                            entry_specs.append((child_location, raw_path))
                else:
                    member = members_by_path.get(child_location)
                    has_non_dir_member = member is not None and (
                        not self._IsArchiveMemberDirectory(member)
                    )

                    if has_non_dir_member and is_dir:
                        dir_location = f"{child_location:s}{separator:s}"
                        entries.append(child_location)
                        entries.append(dir_location)
                        entry_specs.append((child_location, None))
                        entry_specs.append((dir_location, None))
                    elif is_dir:
                        dir_location = (
                            f"{child_location:s}{separator:s}"
                            if trailing_slash_for_directories
                            else child_location
                        )
                        entries.append(dir_location)
                        entry_specs.append((dir_location, None))
                    else:
                        entries.append(child_location)
                        entry_specs.append((child_location, None))

            finalized_children[parent_directory] = entries
            finalized_entry_specs[parent_directory] = entry_specs

        self._children_by_directory = finalized_children
        self._directory_entry_specs = finalized_entry_specs
        self._directory_paths = directory_paths
        self._members_by_archive_path = members_by_archive_path or {}
        self._members_by_path = members_by_path

    def _GetArchiveMemberByLocation(self, location, archive_path=None):
        """Retrieves the archive member for a normalized location.

        Args:
          location (str): path location starting with '/'.
          archive_path (Optional[str]): path as stored in the archive.

        Returns:
          object: archive member or None if not available.
        """
        normalized_location = self.NormalizeLocation(location)
        if normalized_location in (None, self.LOCATION_ROOT):
            return None

        if archive_path is not None:
            if not isinstance(archive_path, str):
                return None

            location_members = self._members_by_archive_path.get(normalized_location)
            if not location_members:
                return None

            member = location_members.get(archive_path)
            if location.endswith(self.PATH_SEPARATOR):
                if member is not None and self._IsArchiveMemberDirectory(member):
                    return member
                return None

            return member

        if location.endswith(self.PATH_SEPARATOR):
            if normalized_location not in self._directory_paths:
                return None

            member = self._members_by_path.get(normalized_location)
            if member is not None and self._IsArchiveMemberDirectory(member):
                return member
            return None

        return self._members_by_path.get(normalized_location)

    def _IndexArchiveMember(
        self,
        children_by_directory,
        directory_paths,
        members_by_path,
        member_path,
        member,
        is_directory,
        is_member_directory,
        members_by_archive_path=None,
    ):
        """Indexes a single archive member into the directory and lookup maps.

        Members whose normalized path escapes the archive root (for example via
        leading '..' segments) or resolves to the archive root itself are
        skipped.

        Args:
          children_by_directory (dict[str, dict[str, None]]): mapping of parent
              directory paths to child location maps.
          directory_paths (set[str]): set of normalized directory paths.
          members_by_path (dict[str, object]): mapping of normalized locations
              to archive member objects.
          member_path (str): raw archive member path.
          member (object): archive member object.
          is_directory (bool): True if the member represents a directory.
          is_member_directory (callable): predicate returning True if an
              existing indexed member represents a directory.
          members_by_archive_path (Optional[dict[str, dict[str, object]]]):
              mapping of normalized locations to ordered raw archive path maps.
        """
        path_segments = self._NormalizeArchivePathSegments(member_path)
        if not path_segments:
            return

        separator = self.PATH_SEPARATOR
        joined_segments = separator.join(path_segments)
        normalized_location = f"{separator:s}{joined_segments:s}"

        if len(path_segments) == 1:
            parent_directory = self.LOCATION_ROOT
        else:
            joined_parent_segments = separator.join(path_segments[:-1])
            parent_directory = f"{separator:s}{joined_parent_segments:s}"
            if parent_directory not in directory_paths:
                current_parent = self.LOCATION_ROOT
                for segment in path_segments[:-1]:
                    if current_parent == self.LOCATION_ROOT:
                        child_directory = f"{separator:s}{segment:s}"
                    else:
                        child_directory = f"{current_parent:s}{separator:s}{segment:s}"
                    if child_directory not in directory_paths:
                        directory_paths.add(child_directory)
                        children_by_directory.setdefault(current_parent, {}).setdefault(
                            child_directory, None
                        )
                    current_parent = child_directory

        if is_directory:
            directory_paths.add(normalized_location)

        existing_member = members_by_path.get(normalized_location)

        # Follow standard archive extractor semantics (last entry wins) for
        # duplicate paths, while keeping a regular member over a colliding
        # directory entry so both /path (file) and /path/ (directory) stay
        # accessible.
        if not is_directory or (
            existing_member is None or is_member_directory(existing_member)
        ):
            members_by_path[normalized_location] = member

        if members_by_archive_path is not None:
            location_members = members_by_archive_path.setdefault(
                normalized_location, {}
            )
            existing_archive_member = location_members.get(member_path)
            if not is_directory or (
                existing_archive_member is None
                or is_member_directory(existing_archive_member)
            ):
                location_members[member_path] = member

        children_by_directory.setdefault(parent_directory, {}).setdefault(
            normalized_location, None
        )

    @classmethod
    def _IsArchiveMemberDirectory(cls, unused_member):
        """Determines if an archive member represents a directory.

        Args:
          unused_member (object): archive member object.

        Returns:
          bool: True if the archive member represents a directory.
        """
        return False

    def _NormalizeArchivePathSegments(self, path):
        """Normalizes an archive member path into safe path segments.

        Resolves '.' and internal '..' segments and rejects paths that escape
        the archive root via '..'.

        Args:
          path (str): raw archive path.

        Returns:
          list[str]: normalized path segments, or None if the path escapes
              the archive root.
        """
        normalized_segments = []
        for segment in path.split(self.PATH_SEPARATOR):
            if not segment or segment == ".":
                continue

            if segment == "..":
                if not normalized_segments:
                    return None
                normalized_segments.pop()
                continue

            normalized_segments.append(segment)

        return normalized_segments

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          bool: True if the file entry exists, False otherwise.
        """
        location = getattr(path_spec, "location", None)
        if not isinstance(location, str) or not location.startswith(self.LOCATION_ROOT):
            return False

        normalized_location = self.NormalizeLocation(location)
        if normalized_location is None:
            return False

        if normalized_location == self.LOCATION_ROOT:
            return True

        archive_path = getattr(path_spec, "archive_path", None)
        if archive_path is not None:
            return (
                self._GetArchiveMemberByLocation(location, archive_path=archive_path)
                is not None
            )

        if location.endswith(self.PATH_SEPARATOR):
            return normalized_location in self._directory_paths

        return (
            normalized_location in self._members_by_path
            or normalized_location in self._directory_paths
        )

    def GetDirectoryEntries(self, location):
        """Retrieves direct child locations for a directory location.

        Args:
          location (str): directory location starting with '/'.

        Returns:
          list[str]: direct child locations.
        """
        normalized_location = self.NormalizeLocation(location)
        if normalized_location is None:
            return []

        return self._children_by_directory.get(normalized_location, [])

    def GetDirectoryEntrySpecs(self, location):
        """Retrieves direct child locations and archive paths for a directory.

        Args:
          location (str): directory location starting with '/'.

        Returns:
          list[tuple[str, Optional[str]]]: direct child locations and raw
              archive paths.
        """
        normalized_location = self.NormalizeLocation(location)
        if normalized_location is None:
            return []

        return self._directory_entry_specs.get(normalized_location, [])

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          FileEntry: a file entry or None if not available.
        """
        location = getattr(path_spec, "location", None)
        if not isinstance(location, str) or not location.startswith(self.LOCATION_ROOT):
            return None

        normalized_location = self.NormalizeLocation(location)
        if normalized_location is None:
            return None

        if normalized_location == self.LOCATION_ROOT:
            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, is_root=True, is_virtual=True
            )

        archive_path = getattr(path_spec, "archive_path", None)
        if archive_path is not None:
            member = self._GetArchiveMemberByLocation(
                location, archive_path=archive_path
            )
            if member is None:
                return None

            kwargs = {self._FILE_ENTRY_MEMBER_ARGUMENT: member}
            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, **kwargs
            )

        if location.endswith(self.PATH_SEPARATOR):
            if normalized_location not in self._directory_paths:
                return None

            member = self._members_by_path.get(normalized_location)
            if member is not None and self._IsArchiveMemberDirectory(member):
                kwargs = {self._FILE_ENTRY_MEMBER_ARGUMENT: member}
                # pylint: disable=not-callable
                return self._FILE_ENTRY_CLASS(
                    self._resolver_context, self, path_spec, **kwargs
                )

            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, is_virtual=True
            )

        member = self._members_by_path.get(normalized_location)
        if member is not None:
            kwargs = {self._FILE_ENTRY_MEMBER_ARGUMENT: member}
            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, **kwargs
            )

        if normalized_location in self._directory_paths:
            # pylint: disable=not-callable
            return self._FILE_ENTRY_CLASS(
                self._resolver_context, self, path_spec, is_virtual=True
            )

        return None

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FileEntry: a file entry or None if not available.
        """
        # pylint: disable=not-callable
        path_spec = self._PATH_SPEC_CLASS(
            location=self.LOCATION_ROOT, parent=self._path_spec.parent
        )
        return self.GetFileEntryByPathSpec(path_spec)

    def GetSubFileEntryByName(self, parent_path_spec, name, case_sensitive=True):
        """Retrieves a direct child file entry by name without instantiating siblings.

        Args:
          parent_path_spec (PathSpec): path specification of the parent directory.
          name (str): name of the child file entry.
          case_sensitive (Optional[bool]): True if the name is case sensitive.

        Returns:
          FileEntry: a file entry or None if not available.
        """
        parent_location = getattr(parent_path_spec, "location", None)
        if not parent_location or not name:
            return None

        if isinstance(parent_location, bytes):
            try:
                parent_location = parent_location.decode(self.encoding)
            except UnicodeDecodeError:
                return None
        elif not isinstance(parent_location, str):
            return None

        child_locations = self.GetDirectoryEntries(parent_location)
        if not child_locations:
            return None

        name_lower = name.lower()
        matching_location = None
        for child_location in child_locations:
            child_name = self.BasenamePath(child_location.rstrip(self.PATH_SEPARATOR))
            if child_name == name:
                matching_location = child_location
                break
            if (
                not case_sensitive
                and matching_location is None
                and child_name is not None
                and child_name.lower() == name_lower
            ):
                matching_location = child_location

        if matching_location is None:
            return None

        # pylint: disable=not-callable
        child_path_spec = self._PATH_SPEC_CLASS(
            location=matching_location, parent=parent_path_spec.parent
        )
        return self.GetFileEntryByPathSpec(child_path_spec)

    def NormalizeLocation(self, location):
        """Normalizes a VFS location within the archive.

        Args:
          location (str): path location starting with '/'.

        Returns:
          str: normalized location starting with '/', or None if invalid.
        """
        if (
            not isinstance(location, str)
            or not location
            or not location.startswith(self.LOCATION_ROOT)
        ):
            return None

        path_segments = self._NormalizeArchivePathSegments(location)
        if path_segments is None:
            return None

        if not path_segments:
            return self.LOCATION_ROOT

        separator = self.PATH_SEPARATOR
        joined_segments = separator.join(path_segments)
        return f"{separator:s}{joined_segments:s}"
