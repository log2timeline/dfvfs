"""A resolver for Windows paths to file system specific formats."""

import collections
import re

from dfvfs.helpers import file_system_searcher
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory


class WindowsPathResolver:
    """Resolver object for Windows paths."""

    _PATH_SEPARATOR = "\\"

    _MAXIMUM_CACHED_DIRECTORY_ENTRIES = 4096

    _UNCACHEABLE_DIRECTORY = object()

    _MAXIMUM_ENVIRONMENT_VARIABLE_EXPANSIONS = 32
    _PATH_EXPANSION_VARIABLE = re.compile(r"^[%][^%]+[%]$")

    # Maximum number of directories to cache the sub file entries of.
    _MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES = 256

    def __init__(self, file_system, mount_point, drive_letter="C"):
        """Initializes a Windows path helper.

        The mount point indicates a path specification where the Windows
        file system is mounted. This can either be a path specification
        into a storage media image or a directory accessible by the operating
        system.

        Args:
          file_system (FileSystem): a file system.
          mount_point (PathSpec): mount point path specification.
          drive_letter (Optional[str]): drive letter used by the file system.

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
        self._directory_cache = collections.OrderedDict()
        self._drive_letter = drive_letter
        self._environment_variables = {}
        self._file_system = file_system
        self._mount_point = mount_point
        self._use_directory_cache = not (
            path_spec_factory.Factory.IsSystemLevelTypeIndicator(
                file_system.type_indicator
            )
        )

    # Windows paths:
    # Device path:                    \\.\PhysicalDrive0
    # Volume device path:             \\.\C:
    # Volume file system path:        \\.\C:\
    # Extended-length path:           \\?\C:\directory\file.txt
    # Extended-length UNC path:       \\?\UNC\server\share\directory\file.txt
    # Local 'absolute' path:          \directory\file.txt
    #                                 \directory\\file.txt
    # Local 'relative' path:          ..\directory\file.txt
    # Local 'relative' path:          .\directory\file.txt
    # Volume 'absolute' path:         C:\directory\file.txt
    # Volume 'relative' path:         C:directory\file.txt
    # UNC path:                       \\server\share\directory\file.txt
    # Path with environment variable: %SystemRoot%\file.txt
    #
    # Note Windows also allows paths like:
    # C:\..\directory\file.txt

    def _GetSubFileEntryByName(self, file_entry, name):
        """Retrieves a sub file entry by name, ignoring case.

        This function prefers the first case sensitive match above the first
        case insensitive match, like the file entry GetSubFileEntryByName
        function with case_sensitive set to False. The sub file entries of
        a directory are only listed once and cached, unless the file system
        is a system level file system, since the directory content could change.

        Args:
          file_entry (FileEntry): file entry of the directory.
          name (str): name of the sub file entry.

        Returns:
          FileEntry: a file entry or None if not available.
        """
        if not self._use_directory_cache:
            try:
                return file_entry.GetSubFileEntryByName(name, case_sensitive=False)
            except (errors.AccessError, errors.BackEndError):
                return None

        cache_key = file_entry.path_spec.comparable
        names = self._directory_cache.get(cache_key, None)
        if names is self._UNCACHEABLE_DIRECTORY:
            self._directory_cache.move_to_end(cache_key)
            try:
                return file_entry.GetSubFileEntryByName(name, case_sensitive=False)
            except (errors.AccessError, errors.BackEndError):
                return None

        if names is None:
            exact_names = {}
            lower_names = {}
            entry_count = 0
            exact_match = False
            matched_entry = None
            name_lower = name.lower()
            cacheable = True
            try:
                for sub_file_entry in file_entry.sub_file_entries:
                    try:
                        sub_file_entry_name = sub_file_entry.name
                    except errors.BackEndError:
                        continue
                    if sub_file_entry_name is None:
                        continue
                    if cacheable:
                        entry_count += 1
                        if entry_count > self._MAXIMUM_CACHED_DIRECTORY_ENTRIES:
                            exact_names.clear()
                            lower_names.clear()
                            cacheable = False
                            if exact_match:
                                break
                        else:
                            exact_names.setdefault(sub_file_entry_name, sub_file_entry)
                            lower_names.setdefault(
                                sub_file_entry_name.lower(), sub_file_entry
                            )

                    if not exact_match and sub_file_entry_name == name:
                        matched_entry = sub_file_entry
                        exact_match = True
                        if not cacheable:
                            break
                    elif (
                        matched_entry is None
                        and sub_file_entry_name.lower() == name_lower
                    ):
                        matched_entry = sub_file_entry
            except (errors.AccessError, errors.BackEndError):
                return matched_entry

            if not cacheable:
                self._directory_cache[cache_key] = self._UNCACHEABLE_DIRECTORY
                if (
                    len(self._directory_cache)
                    > self._MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES
                ):
                    self._directory_cache.popitem(last=False)
                return matched_entry

            names = (exact_names, lower_names)
            self._directory_cache[cache_key] = names

            if len(self._directory_cache) > self._MAXIMUM_NUMBER_OF_CACHED_DIRECTORIES:
                self._directory_cache.popitem(last=False)
        else:
            self._directory_cache.move_to_end(cache_key)

        exact_names, lower_names = names
        sub_file_entry = exact_names.get(name, None)
        if sub_file_entry is None:
            sub_file_entry = lower_names.get(name.lower(), None)
        return sub_file_entry

    def _PathStripPrefix(self, path):
        """Strips the prefix from a path.

        Args:
          path (str): Windows path to strip the prefix from.

        Returns:
          str: path without the prefix or None if the path is not supported.
        """
        if path.startswith("\\\\.\\") or path.startswith("\\\\?\\"):
            if len(path) < 7 or path[5] != ":" or path[6] != self._PATH_SEPARATOR:
                # Cannot handle a non-volume path.
                return None

            path = path[7:]

        elif path.startswith("\\\\"):
            # Cannot handle an UNC path.
            return None

        elif len(path) >= 3 and path[1] == ":":
            # Check if the path is a Volume 'absolute' path.
            if path[2] != self._PATH_SEPARATOR:
                # Cannot handle a Volume 'relative' path.
                return None

            path = path[3:]

        elif path.startswith("\\"):
            path = path[1:]

        else:
            # Cannot handle a relative path.
            return None

        return path

    def _ResolvePath(self, path, expand_variables=True):
        """Resolves a Windows path in file system specific format.

        This function will check if the individual path segments exists within
        the file system. For this it will prefer the first case sensitive match
        above a case insensitive match. If no match was found None is returned.

        Args:
          path (str): Windows path to resolve.
          expand_variables (Optional[bool]): True if path variables should be
              expanded or not.

        Returns:
          tuple[str, PathSpec]: location and matching path specification or
              (None, None) if not available.
        """
        # Allow for paths that start with an environment variable, for example
        # %SystemRoot%\file.txt
        if path.startswith("%"):
            path_segment, _, _ = path.partition(self._PATH_SEPARATOR)
            if not self._PATH_EXPANSION_VARIABLE.match(path_segment):
                path = None
        else:
            path = self._PathStripPrefix(path)

        if path is None:
            return None, None

        if path_spec_factory.Factory.IsSystemLevelTypeIndicator(
            self._file_system.type_indicator
        ) or (
            self._file_system.type_indicator == definitions.TYPE_INDICATOR_KERAMICS
            and getattr(self._mount_point, "type_indicator", None)
            == definitions.TYPE_INDICATOR_KERAMICS
        ):
            file_entry = self._file_system.GetFileEntryByPathSpec(self._mount_point)
            expanded_path_segments = self._file_system.SplitPath(
                self._mount_point.location
            )
        else:
            file_entry = self._file_system.GetRootFileEntry()
            expanded_path_segments = []

        number_of_expanded_path_segments = 0
        number_of_variable_expansions = 0

        search_path_segments = path.split(self._PATH_SEPARATOR)
        while search_path_segments:
            path_segment = search_path_segments.pop(0)
            if file_entry is None:
                return None, None

            # Ignore empty path segments or path segments containing a single dot.
            if not path_segment or path_segment == ".":
                continue

            if path_segment == "..":
                # Only allow to traverse back up to the mount point.
                if number_of_expanded_path_segments > 0:
                    _ = expanded_path_segments.pop()
                    number_of_expanded_path_segments -= 1
                    file_entry = file_entry.GetParentFileEntry()
                continue

            if expand_variables and self._PATH_EXPANSION_VARIABLE.match(path_segment):
                expanded_value = self._environment_variables.get(
                    path_segment[1:-1].upper()
                )
                if expanded_value is not None:
                    number_of_variable_expansions += 1
                    if (
                        number_of_variable_expansions
                        > self._MAXIMUM_ENVIRONMENT_VARIABLE_EXPANSIONS
                    ):
                        return None, None

                    # Prepend all expanded segments so empty, ".", and ".."
                    # segments are processed uniformly.
                    expanded_segments = expanded_value.split(self._PATH_SEPARATOR)
                    expanded_segments.extend(search_path_segments)
                    search_path_segments = expanded_segments
                    continue

            sub_file_entry = self._GetSubFileEntryByName(file_entry, path_segment)
            if sub_file_entry is None:
                return None, None

            expanded_path_segments.append(sub_file_entry.name)
            number_of_expanded_path_segments += 1
            file_entry = sub_file_entry

        if file_entry is None:
            return None, None

        location = self._file_system.JoinPath(expanded_path_segments)
        if (
            getattr(self._file_system, "PATH_SEPARATOR", None) == "\\"
            and len(location) == 2
            and location[1] == ":"
        ):
            location = f"{location:s}\\"
        return location, file_entry.path_spec

    def GetWindowsPath(self, path_spec):
        """Returns the Windows path based on a resolved path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          str: corresponding Windows path or None if the Windows path could not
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
            mount_point_path_segments = file_system_searcher.NormalizePathSegments(
                self._file_system.SplitPath(self._mount_point.location)
            )
            normalized_path_segments = file_system_searcher.NormalizePathSegments(
                path_segments
            )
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
            path_segments = file_system_searcher.GetKeramicsRelativePathSegments(
                self._file_system, path_spec, self._mount_point, path_segments
            )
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

        path = self._PATH_SEPARATOR.join(path_segments)
        return f"{self._drive_letter:s}:\\{path:s}"

    def ResolvePath(self, path, expand_variables=True):
        """Resolves a Windows path in file system specific format.

        Args:
          path (str): Windows path to resolve.
          expand_variables (Optional[bool]): True if path variables should be
              expanded or not.

        Returns:
          PathSpec: path specification in file system specific format.
        """
        location, path_spec = self._ResolvePath(path, expand_variables=expand_variables)

        if not location or not path_spec:
            return None

        if self._file_system.type_indicator == definitions.TYPE_INDICATOR_KERAMICS:
            return path_spec

        # Note that we don't want to set the keyword arguments when not used because
        # the path specification base class will check for unused keyword arguments
        # and raise.
        kwargs = path_spec_factory.Factory.GetProperties(path_spec)

        kwargs["location"] = location
        if not path_spec_factory.Factory.IsSystemLevelTypeIndicator(
            self._file_system.type_indicator
        ):
            kwargs["parent"] = self._mount_point
        elif self._mount_point.HasParent():
            kwargs["parent"] = self._mount_point.parent

        return path_spec_factory.Factory.NewPathSpec(
            self._file_system.type_indicator, **kwargs
        )

    def SetEnvironmentVariable(self, name, value):
        """Sets an environment variable in the Windows path helper.

        Args:
          name (str): name of the environment variable without enclosing
              %-characters, for example SystemRoot as in %SystemRoot%.
          value (str): value of the environment variable.
        """
        if not isinstance(value, str):
            return

        if value.startswith("%"):
            path_segment, _, _ = value.partition(self._PATH_SEPARATOR)
            if not self._PATH_EXPANSION_VARIABLE.match(path_segment):
                value = None
        elif len(value) == 2 and value[1] == ":":
            value = ""
        else:
            stripped_value = self._PathStripPrefix(value)
            if stripped_value is not None:
                value = stripped_value
            elif not value or value.startswith("\\") or ":" in value:
                value = None

        if value is not None:
            self._environment_variables[name.upper()] = value
