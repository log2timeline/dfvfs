"""A searcher to find file entries within a file system."""

import re

try:
    import re._constants as sre_constants
except ImportError:
    import sre_constants  # pylint: disable=deprecated-module

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import glob2regex
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import keramics_path_spec


def NormalizePathSegments(path_segments):
    """Resolves '.' and '..' segments in a split path.

    Args:
      path_segments (list[str]): split path segments.

    Returns:
      list[str]: normalized path segments, or None if '..' escapes above root.
    """
    normalized = []
    minimum_depth = 0
    segments = path_segments
    if (
        segments
        and len(segments[0]) == 2
        and segments[0][0].isalpha()
        and segments[0][1] == ":"
    ):
        normalized.append(segments[0])
        minimum_depth = 1
        segments = segments[1:]

    for segment in segments:
        if segment == ".":
            continue
        if segment == "..":
            if len(normalized) <= minimum_depth:
                return None
            normalized.pop()
        else:
            normalized.append(segment)
    return normalized


def GetKeramicsRelativePathSegments(file_system, path_spec, mount_point, path_segments):
    """Returns normalized Keramics path segments relative to a mount point.

    Args:
      file_system (FileSystem): Keramics file system.
      path_spec (PathSpec): target path specification.
      mount_point (PathSpec): Keramics mount point path specification.
      path_segments (list[str]): split target path segments.

    Returns:
      list[str]: relative path segments inside mount_point.

    Raises:
      PathSpecError: if path_spec does not belong to mount_point.
    """
    mount_location = getattr(mount_point, "location", None)
    location = getattr(path_spec, "location", None)
    if (
        getattr(path_spec, "type_indicator", None)
        != definitions.TYPE_INDICATOR_KERAMICS
        or getattr(mount_point, "type_indicator", None)
        != definitions.TYPE_INDICATOR_KERAMICS
        or mount_location is None
        or location is None
        or keramics_path_spec.KeramicsPathSpec.GetRootLocationString(location)
        != keramics_path_spec.KeramicsPathSpec.GetRootLocationString(mount_location)
    ):
        raise errors.PathSpecError("Path specification does not contain mount point.")

    mount_point_path_segments = NormalizePathSegments(
        file_system.SplitPath(mount_location)
    )
    normalized_path_segments = NormalizePathSegments(path_segments)
    if (
        normalized_path_segments is None
        or mount_point_path_segments is None
        or normalized_path_segments[: len(mount_point_path_segments)]
        != mount_point_path_segments
    ):
        raise errors.PathSpecError("Path specification does not contain mount point.")

    return normalized_path_segments[len(mount_point_path_segments) :]


class FindSpec:
    """Find specification."""

    def __init__(
        self,
        case_sensitive=True,
        file_entry_types=None,
        is_allocated=True,
        location=None,
        location_glob=None,
        location_regex=None,
        location_separator="/",
    ):
        """Initializes a find specification.

        Args:
          case_sensitive (Optional[bool]): True if string matches should be case
              sensitive.
          file_entry_types (Optional[list[str]]): file entry types, where
              None indicates no preference.
          is_allocated (Optional[bool]): True if the file entry should be
              allocated, where None represents no preference.
          location (Optional[str|list[str]]): location or location segments,
              where None indicates no preference. The location should be defined
              relative to the root of the file system. Note that the string will
              be split into segments based on the file system specific path
              segment separator.
          location_glob (Optional[str:list[str]]): location glob or location glob
              segments, where None indicates no preference. The location glob
              should be defined relative to the root of the file system. The default
              is None. Note that the string will be split into segments based on
              the file system specific path segment separator.
          location_regex (Optional[str|list[str]]): location regular expression or
              location regular expression segments, where None indicates no
              preference. The location regular expression should be defined
              relative to the root of the file system. The default is None. Note
              that the string will be split into segments based on the file system
              specific path segment separator.
          location_separator (str): location segment separator.

        Raises:
          TypeError: if the location, location_glob or location_regex type
              is not supported.
          ValueError: if the location, location_glob or location_regex arguments
              are used at the same time, or if location separator is missing and
              the location argument is of type string.
        """
        location_arguments = [
            argument
            for argument in (location, location_glob, location_regex)
            if argument is not None
        ]

        if len(location_arguments) > 1:
            raise ValueError(
                (
                    "The location, location_glob and location_regex arguments cannot "
                    "be used at same time."
                )
            )

        if (
            location_arguments
            and isinstance(location_arguments[0], str)
            and not location_separator
        ):
            raise ValueError("Missing location separator.")

        super().__init__()
        self._file_entry_types = file_entry_types
        self._is_allocated = is_allocated
        self._is_case_sensitive = case_sensitive
        self._compiled_location_segments = None
        self._is_regex = False
        self._location = None
        self._location_regex = None
        self._location_segments = None
        self._number_of_location_segments = None

        if location is not None:
            if isinstance(location, str):
                self._location = location

            elif isinstance(location, list):
                self._location_segments = list(location)

            else:
                location_type = type(location)
                raise TypeError(f"Unsupported location type: {location_type!s}.")

        elif location_glob is not None:
            if isinstance(location_glob, str):
                location_segments = self._SplitPath(location_glob, location_separator)
                self._location_segments = [
                    self._ConvertLocationGlob2Regex(location_segment)
                    for location_segment in location_segments
                ]

            elif isinstance(location_glob, list):
                self._location_segments = []
                for location_segment in location_glob:
                    location_regex = self._ConvertLocationGlob2Regex(location_segment)

                    self._location_segments.append(location_regex)

            else:
                location_glob_type = type(location_glob)
                raise TypeError(
                    f"Unsupported location_glob type: {location_glob_type!s}."
                )

            self._is_regex = True

        elif location_regex is not None:
            if isinstance(location_regex, str):
                self._location_regex = location_regex

            elif isinstance(location_regex, list):
                self._location_segments = list(location_regex)

            else:
                location_regex_type = type(location_regex)
                raise TypeError(
                    f"Unsupported location_regex type: {location_regex_type!s}."
                )

            self._is_regex = True

        if self._location is not None:
            self._location_segments = self._SplitPath(
                self._location, location_separator
            )

        elif self._location_regex is not None:
            if location_separator == "\\":
                # The backslash '\' is escaped within a regular expression.
                location_separator = "\\\\"
            self._location_segments = self._SplitPath(
                self._location_regex, location_separator
            )

        if self._location_segments is not None:
            self._compiled_location_segments = self._CompileLocationSegments()
            self._number_of_location_segments = len(self._location_segments)

        # TODO: add support for name
        # TODO: add support for owner (user, group)
        # TODO: add support for permissions (mode)
        # TODO: add support for size
        # TODO: add support for time values
        # TODO: add support for expression, for example:
        # attribute['$FILE_NAME'].creation_type == 'x'

    def _CheckFileEntryType(self, file_entry):
        """Checks the file entry type find specifications.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if
              not or None if no file entry type specification is defined.
        """
        if not self._file_entry_types:
            return None

        return (
            self._CheckIsDevice(file_entry)
            or self._CheckIsDirectory(file_entry)
            or self._CheckIsFile(file_entry)
            or self._CheckIsLink(file_entry)
            or self._CheckIsPipe(file_entry)
            or self._CheckIsSocket(file_entry)
            or self._CheckIsWhiteout(file_entry)
        )

    def _CheckIsAllocated(self, file_entry):
        """Checks the is_allocated find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if
              not or None if no allocation specification is defined.
        """
        if self._is_allocated is None:
            return None
        return self._is_allocated == file_entry.IsAllocated()

    def _CheckIsDevice(self, file_entry):
        """Checks the is_device find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_DEVICE in self._file_entry_types:
            return file_entry.IsDevice()

        if (
            definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE in self._file_entry_types
            and file_entry.entry_type == definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE
        ):
            return True

        if (
            definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE in self._file_entry_types
            and file_entry.entry_type == definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE
        ):
            return True

        return False

    def _CheckIsDirectory(self, file_entry):
        """Checks the is_directory find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_DIRECTORY not in self._file_entry_types:
            return False
        return file_entry.IsDirectory()

    def _CheckIsFile(self, file_entry):
        """Checks the is_file find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_FILE not in self._file_entry_types:
            return False
        return file_entry.IsFile()

    def _CheckIsLink(self, file_entry):
        """Checks the is_link find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_LINK not in self._file_entry_types:
            return False
        return file_entry.IsLink()

    def _CheckIsPipe(self, file_entry):
        """Checks the is_pipe find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_PIPE not in self._file_entry_types:
            return False
        return file_entry.IsPipe()

    def _CheckIsSocket(self, file_entry):
        """Checks the is_socket find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_SOCKET not in self._file_entry_types:
            return False
        return file_entry.IsSocket()

    def _CheckIsWhiteout(self, file_entry):
        """Checks the is_whiteout find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the file entry matches the find specification, False if not.
        """
        if definitions.FILE_ENTRY_TYPE_WHITEOUT not in self._file_entry_types:
            return False
        return file_entry.entry_type == definitions.FILE_ENTRY_TYPE_WHITEOUT

    def _CompareWithLocationSegment(
        self, location_segment, segment_index, location_segment_lower=None
    ):
        """Compares a location segment against a find specification.

        Args:
          location_segment (str): location segment.
          segment_index (int): index of the location segment to compare against,
              where 0 represents the root segment.
          location_segment_lower (Optional[str]): lower case variant of the
              location segment, which is determined if not provided.

        Returns:
          bool: True if the location segment of the file entry matches that of the
              find specification, False if not or if the find specification has no
              location defined.
        """
        if (
            self._location_segments is None
            or segment_index < 0
            or segment_index > self._number_of_location_segments
        ):
            return False

        # Note that the root has no entry in the location segments and
        # no name to match.
        if segment_index == 0:
            return True

        segment_name = self._compiled_location_segments[segment_index - 1]

        if self._is_regex:
            # A location segment with an invalid regular expression never matches.
            if segment_name is None:
                return False

            return bool(
                segment_name.fullmatch(location_segment)
            )  # pylint: disable=no-member

        if self._is_case_sensitive:
            return bool(segment_name == location_segment)

        if location_segment_lower is None:
            location_segment_lower = location_segment.lower()

        return bool(segment_name == location_segment_lower)

    def _CompileLocationSegments(self):
        """Compiles the location segments for comparison.

        Regular expression location segments are compiled, where a location
        segment with an invalid regular expression is represented by None.
        Location segments of a case insensitive find specification are converted
        to lower case.

        Returns:
          list[object]: compiled location segments.
        """
        # Allow '\n' to be matched by '.' and make '\w', '\W', '\b', '\B',
        # '\d', '\D', '\s' and '\S' Unicode safe.
        flags = re.DOTALL | re.UNICODE
        if not self._is_case_sensitive:
            flags |= re.IGNORECASE

        compiled_location_segments = []
        for location_segment in self._location_segments:
            if isinstance(location_segment, str):
                if self._is_regex:
                    try:
                        location_segment = re.compile(location_segment, flags=flags)
                    except sre_constants.error:
                        location_segment = None

                elif not self._is_case_sensitive:
                    location_segment = location_segment.lower()

            compiled_location_segments.append(location_segment)

        return compiled_location_segments

    def _ConvertLocationGlob2Regex(self, location_glob):
        """Converts a location glob into a regular expression.

        Args:
          location_glob (str): location glob pattern.

        Returns:
          str: location regular expression pattern.
        """
        return glob2regex.Glob2Regex(location_glob)

    def _SplitPath(self, path, path_separator):
        """Splits the path into path segments.

        Args:
          path (str): path.
          path_separator (str): path separator.

        Returns:
          list[str]: path segments without the root path segment, which is
              an empty string.
        """
        # Split the path with the path separator and remove empty path segments.
        return list(filter(None, path.split(path_separator)))

    def AtLastLocationSegment(self, segment_index):
        """Determines if the a location segment is the last one or greater.

        Args:
          segment_index (int): index of the location path segment.

        Returns:
          bool: True if at maximum depth, False if not.
        """
        return bool(
            self._location_segments is not None
            and segment_index >= self._number_of_location_segments
        )

    def CompareLocation(self, file_entry, mount_point=None):
        """Compares a file entry location against the find specification.

        Args:
          file_entry (FileEntry): file entry.
          mount_point (Optional[PathSpec]): mount point path specification that
              refers to the base location of the file system. The mount point
              is ignored if it is not an OS path specification.

        Returns:
          bool: True if the location of the file entry matches that of the find
              specification, False if not or if the find specification has no
              location defined.

        Raises:
          ValueError: if mount point is set and is of type OS and the location of
              the path specification of the file entry falls outside the mount
              point.
        """
        if not file_entry:
            return False

        file_system = file_entry.GetFileSystem()

        return self.ComparePathSpecLocation(
            file_entry.path_spec, file_system, mount_point=mount_point
        )

    def CompareNameWithLocationSegment(
        self, file_entry, segment_index, name=None, name_lower=None
    ):
        """Compares a file entry name against a find specification location segment.

        Args:
          file_entry (FileEntry): file entry.
          segment_index (int): index of the location segment to compare against,
              where 0 represents the root segment.
          name (Optional[str]): name of the file entry, which is determined
              if not provided.
          name_lower (Optional[str]): lower case variant of the name of the
              file entry, which is determined if not provided.

        Returns:
          bool: True if the location segment of the file entry matches that of the
              find specification, False if not or if the find specification has no
              location defined.
        """
        if name is None:
            name = file_entry.name

        return self._CompareWithLocationSegment(
            name, segment_index, location_segment_lower=name_lower
        )

    def ComparePathSpecLocation(
        self, path_spec, file_system, mount_point=None, mount_point_segments=None
    ):
        """Compares a path specification location against the find specification.

        Args:
          path_spec (PathSpec): path specification.
          file_system (FileSystem): file system.
          mount_point (Optional[PathSpec]): mount point path specification that
              refers to the base location of the file system. The mount point
              is ignored if it is not an OS path specification.
          mount_point_segments (Optional[list[str]]): pre-split mount point
              location segments.

        Returns:
          bool: True if the location of the file entry matches that of the find
              specification, False if not or if the find specification has no
              location defined.

        Raises:
          ValueError: if mount point is set and is of type OS and the location of
              the path specification of the file entry falls outside the mount
              point.
        """
        location = getattr(path_spec, "location", None)
        if self._location_segments is None or location is None:
            return False

        location_segments = file_system.SplitPath(location)

        if mount_point and path_spec.type_indicator == mount_point.type_indicator:
            if mount_point.IsSystemLevel():
                if getattr(path_spec, "parent", None) != getattr(
                    mount_point, "parent", None
                ):
                    raise ValueError(
                        "File entry path specification parent does not match "
                        "mount point."
                    )
                if mount_point_segments is None:
                    mount_point_segments = file_system.SplitPath(mount_point.location)
                normalized_location = NormalizePathSegments(location_segments)
                normalized_mount_point = NormalizePathSegments(mount_point_segments)
                if (
                    normalized_location is None
                    or normalized_mount_point is None
                    or normalized_location[: len(normalized_mount_point)]
                    != normalized_mount_point
                ):
                    raise ValueError(
                        "File entry path specification location not inside "
                        "mount point."
                    )

                location_segments = normalized_location[len(normalized_mount_point) :]

            elif path_spec.type_indicator == definitions.TYPE_INDICATOR_KERAMICS:
                mount_location = getattr(mount_point, "location", None)
                if (
                    mount_location is None
                    or keramics_path_spec.KeramicsPathSpec.GetRootLocationString(
                        location
                    )
                    != keramics_path_spec.KeramicsPathSpec.GetRootLocationString(
                        mount_location
                    )
                ):
                    raise ValueError(
                        "File entry path specification does not match mount point."
                    )
                if mount_point_segments is None:
                    mount_point_segments = file_system.SplitPath(mount_location)
                normalized_location = NormalizePathSegments(location_segments)
                normalized_mount_point = NormalizePathSegments(mount_point_segments)
                if (
                    normalized_location is None
                    or normalized_mount_point is None
                    or normalized_location[: len(normalized_mount_point)]
                    != normalized_mount_point
                ):
                    raise ValueError(
                        "File entry path specification location not inside "
                        "mount point."
                    )

                location_segments = normalized_location[len(normalized_mount_point) :]

            elif path_spec.type_indicator == definitions.TYPE_INDICATOR_OVERLAY:
                if getattr(path_spec, "upper_path_spec", None) != getattr(
                    mount_point, "upper_path_spec", None
                ) or getattr(path_spec, "lower_path_specs", ()) != getattr(
                    mount_point, "lower_path_specs", ()
                ):
                    raise ValueError(
                        "File entry path specification does not match mount point."
                    )
                if mount_point_segments is None:
                    mount_point_segments = file_system.SplitPath(mount_point.location)
                normalized_location = NormalizePathSegments(location_segments)
                normalized_mount_point = NormalizePathSegments(mount_point_segments)
                if (
                    normalized_location is None
                    or normalized_mount_point is None
                    or normalized_location[: len(normalized_mount_point)]
                    != normalized_mount_point
                ):
                    raise ValueError(
                        "File entry path specification location not inside "
                        "mount point."
                    )

                location_segments = normalized_location[len(normalized_mount_point) :]

        if len(location_segments) != self._number_of_location_segments:
            return False

        for segment_index in range(self._number_of_location_segments):
            location_segment = location_segments[segment_index]

            if not self._CompareWithLocationSegment(
                location_segment, segment_index + 1
            ):
                return False

        return True

    def CompareTraits(self, file_entry):
        """Compares a file entry traits against the find specification.

        Args:
          file_entry (FileEntry): file entry.

        Returns:
          bool: True if the traits of the file entry, such as type, matches the
              find specification, False otherwise.
        """
        match = self._CheckFileEntryType(file_entry)
        if match is not None and not match:
            return False

        match = self._CheckIsAllocated(file_entry)
        if match is not None and not match:
            return False

        return True

    def HasLocation(self):
        """Determines if the find specification has a location defined.

        Returns:
          bool: True if find specification has a location defined, False if not.
        """
        return self._location_segments is not None

    def IsLastLocationSegment(self, segment_index):
        """Determines if the a location segment is the last one.

        Args:
          segment_index (int): index of the location path segment.

        Returns:
          bool: True if at maximum depth, False if not.
        """
        return bool(
            self._location_segments is not None
            and segment_index == self._number_of_location_segments
        )


class FileSystemSearcher:
    """Searcher to find file entries within a file system."""

    _MAXIMUM_DEPTH = 256

    def __init__(self, file_system, mount_point):
        """Initializes a file system searcher.

        Args:
          file_system (FileSystem): file system.
          mount_point (PathSpec): mount point path specification that refers
              to the base location of the file system.

        Raises:
          PathSpecError: if the mount point path specification is incorrect.
          ValueError: when file system or mount point is not set.
        """
        if not file_system or not mount_point:
            raise ValueError("Missing file system or mount point value.")

        if path_spec_factory.Factory.IsSystemLevelTypeIndicator(
            file_system.type_indicator
        ):
            if not hasattr(mount_point, "location"):
                raise errors.PathSpecError(
                    "Mount point path specification missing location."
                )

        super().__init__()
        self._file_system = file_system
        self._mount_point = mount_point
        self._mount_point_segments = None
        if (
            (
                mount_point.IsSystemLevel()
                or mount_point.type_indicator
                in (
                    definitions.TYPE_INDICATOR_KERAMICS,
                    definitions.TYPE_INDICATOR_OVERLAY,
                )
            )
            and file_system.type_indicator == mount_point.type_indicator
            and getattr(mount_point, "location", None)
        ):
            self._mount_point_segments = file_system.SplitPath(mount_point.location)

    def _FindInFileEntry(
        self, file_entry, find_specs, segment_index, visited_directories=None
    ):
        """Searches for matching file entries within the file entry.

        Args:
          file_entry (FileEntry): file entry.
          find_specs (list[FindSpec]): find specifications.
          segment_index (int): index of the location path segment to compare.
          visited_directories (Optional[set[tuple]]): active ancestor directory
              keys along the current recursion path for cycle detection.

        Yields:
          PathSpec: path specification of a matching file entry.
        """
        if visited_directories is None:
            visited_directories = set()

        name = None
        name_lower = None

        sub_find_specs = []
        for find_spec in find_specs:
            has_location = find_spec.HasLocation()
            if not has_location:
                if find_spec.CompareTraits(file_entry):
                    yield file_entry.path_spec
                sub_find_specs.append(find_spec)
                continue

            if name is None:
                name = file_entry.name
                name_lower = name.lower() if name is not None else None

            if name is None:
                continue

            # Do a quick check to see if the current location segment matches.
            location_match = find_spec.CompareNameWithLocationSegment(
                file_entry, segment_index, name=name, name_lower=name_lower
            )
            is_last_location_segment = find_spec.IsLastLocationSegment(segment_index)

            if location_match and is_last_location_segment:
                # Check if the full location matches.
                location_match = find_spec.ComparePathSpecLocation(
                    file_entry.path_spec,
                    self._file_system,
                    mount_point=self._mount_point,
                    mount_point_segments=self._mount_point_segments,
                )

            if location_match and is_last_location_segment:
                if find_spec.CompareTraits(file_entry):
                    yield file_entry.path_spec

            at_last_location_segment = find_spec.AtLastLocationSegment(segment_index)
            if location_match and not at_last_location_segment:
                sub_find_specs.append(find_spec)

        if (
            sub_find_specs
            and segment_index < self._MAXIMUM_DEPTH
            and file_entry.IsDirectory()
        ):
            directory_key = self._GetDirectoryKey(file_entry)
            if directory_key in visited_directories:
                return

            visited_directories.add(directory_key)
            segment_index += 1
            try:
                for sub_file_entry in file_entry.sub_file_entries:
                    try:
                        yield from self._FindInFileEntry(
                            sub_file_entry,
                            sub_find_specs,
                            segment_index,
                            visited_directories=visited_directories,
                        )
                    except (errors.AccessError, errors.BackEndError):
                        continue

            except (errors.AccessError, errors.BackEndError):
                pass
            finally:
                visited_directories.discard(directory_key)

    @classmethod
    def _GetDirectoryKey(cls, file_entry):
        """Determines a stable identity key for directory cycle detection.

        Args:
          file_entry (FileEntry): directory file entry.

        Returns:
          tuple: identity key for the directory.
        """
        path_spec = file_entry.path_spec
        for attribute_name in ("inode", "mft_entry", "identifier"):
            value = getattr(path_spec, attribute_name, None)
            if value is not None:
                return (path_spec.type_indicator, attribute_name, value)

        get_own_comparable_key = getattr(path_spec, "GetOwnComparableKey", None)
        if callable(get_own_comparable_key):
            return get_own_comparable_key()

        return (path_spec.type_indicator, getattr(path_spec, "location", None))

    def Find(self, find_specs=None):
        """Searches for matching file entries within the file system.

        Args:
          find_specs (Optional[list[FindSpec]]): find specifications, where None
              will return all allocated file entries.

        Yields:
          PathSpec: path specification of a matching file entry.
        """
        if not find_specs:
            find_specs = [FindSpec()]

        if path_spec_factory.Factory.IsSystemLevelTypeIndicator(
            self._file_system.type_indicator
        ) or (
            self._file_system.type_indicator
            in (
                definitions.TYPE_INDICATOR_KERAMICS,
                definitions.TYPE_INDICATOR_OVERLAY,
            )
            and getattr(self._mount_point, "type_indicator", None)
            == self._file_system.type_indicator
        ):
            file_entry = self._file_system.GetFileEntryByPathSpec(self._mount_point)
        else:
            file_entry = self._file_system.GetRootFileEntry()

        # Note that APFS can have a volume without a root directory.
        if file_entry:
            yield from self._FindInFileEntry(file_entry, find_specs, 0)

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileEntry: file entry or None.
        """
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetRelativePath(self, path_spec):
        """Returns the relative path based on a resolved path specification.

        The relative path is the location of the upper most path specification.
        The the location of the mount point is stripped off if relevant.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          str: corresponding relative path or None if the relative path could not
              be determined.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        location = getattr(path_spec, "location", None)
        if location is None:
            raise errors.PathSpecError("Path specification missing location.")

        path_segments = self._file_system.SplitPath(location)

        if path_spec_factory.Factory.IsSystemLevelTypeIndicator(
            self._file_system.type_indicator
        ):
            if getattr(path_spec, "type_indicator", None) != (
                self._mount_point.type_indicator
            ) or getattr(path_spec, "parent", None) != getattr(
                self._mount_point, "parent", None
            ):
                raise errors.PathSpecError(
                    "Path specification does not contain mount point."
                )

            mount_point_path_segments = NormalizePathSegments(
                self._file_system.SplitPath(self._mount_point.location)
            )
            normalized_path_segments = NormalizePathSegments(path_segments)
            if (
                normalized_path_segments is None
                or mount_point_path_segments is None
                or normalized_path_segments[: len(mount_point_path_segments)]
                != mount_point_path_segments
            ):
                raise errors.PathSpecError(
                    "Path specification does not contain mount point."
                )

            path_segments = normalized_path_segments[len(mount_point_path_segments) :]
        elif self._file_system.type_indicator == definitions.TYPE_INDICATOR_KERAMICS:
            path_segments = GetKeramicsRelativePathSegments(
                self._file_system, path_spec, self._mount_point, path_segments
            )
        elif self._file_system.type_indicator == definitions.TYPE_INDICATOR_OVERLAY:
            if (
                getattr(path_spec, "type_indicator", None)
                != definitions.TYPE_INDICATOR_OVERLAY
                or getattr(self._mount_point, "type_indicator", None)
                != definitions.TYPE_INDICATOR_OVERLAY
                or getattr(path_spec, "upper_path_spec", None)
                != getattr(self._mount_point, "upper_path_spec", None)
                or getattr(path_spec, "lower_path_specs", ())
                != getattr(self._mount_point, "lower_path_specs", ())
            ):
                raise errors.PathSpecError(
                    "Path specification does not contain mount point."
                )

            mount_point_path_segments = NormalizePathSegments(
                self._file_system.SplitPath(self._mount_point.location)
            )
            normalized_path_segments = NormalizePathSegments(path_segments)
            if (
                normalized_path_segments is None
                or mount_point_path_segments is None
                or normalized_path_segments[: len(mount_point_path_segments)]
                != mount_point_path_segments
            ):
                raise errors.PathSpecError(
                    "Path specification does not contain mount point."
                )

            path_segments = normalized_path_segments[len(mount_point_path_segments) :]
        else:
            if (
                getattr(path_spec, "type_indicator", None)
                != self._file_system.type_indicator
            ):
                raise errors.PathSpecError(
                    "Path specification does not match file system."
                )

            if not hasattr(path_spec, "parent"):
                raise errors.PathSpecError("Path specification missing parent.")

            if path_spec.parent != self._mount_point:
                raise errors.PathSpecError(
                    "Path specification does not contain mount point."
                )

        return "".join(
            [
                self._file_system.PATH_SEPARATOR,
                self._file_system.PATH_SEPARATOR.join(path_segments),
            ]
        )

    def SplitPath(self, path):
        """Splits the path into path segments.

        Args:
          path (str): path.

        Returns:
          list[str]: path segments without the root path segment, which is an
              empty string.
        """
        return self._file_system.SplitPath(path)
