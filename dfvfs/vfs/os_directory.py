"""The operating system directory implementation."""

import os

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import os_path_spec
from dfvfs.vfs import directory


class OSDirectory(directory.Directory):
    """File system directory that uses the operating system."""

    def __init__(self, file_system, path_spec, resolved_location=None):
        """Initializes a directory.

        Args:
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          resolved_location (Optional[str]): resolved host filesystem path
              for mounted OS directories.
        """
        super().__init__(file_system, path_spec)
        self._resolved_location = resolved_location

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          OSPathSpec: a path specification.

        Raises:
          AccessError: if the access to list the directory was denied.
          BackEndError: if the directory could not be listed.
        """
        for path_spec, _ in self.GetEntriesWithLocations():
            yield path_spec

    def GetEntriesWithLocations(self):
        """Retrieves directory entries paired with their host locations.

        Yields:
          tuple[OSPathSpec, str]: child path specification and host location.

        Raises:
          AccessError: if the access to list the directory was denied.
          BackEndError: if the directory could not be listed.
        """
        path_spec_location = getattr(self.path_spec, "location", None)
        is_mounted = bool(
            getattr(self.path_spec, "HasParent", None)
            and self.path_spec.HasParent()
            and self.path_spec.parent.type_indicator == definitions.TYPE_INDICATOR_MOUNT
        )
        if self._resolved_location is not None:
            scan_location = self._resolved_location
        elif is_mounted:
            scan_location = self._file_system.ResolvePathSpec(self.path_spec).location
        else:
            scan_location = path_spec_location
        if scan_location is not None:
            # Windows will raise WindowsError, which can be caught by OSError,
            # if the process has no access to list the directory. The os.access()
            # function cannot be used since it will return true even when os.listdir()
            # fails.
            try:
                with os.scandir(scan_location) as directory_entries:
                    for directory_entry in directory_entries:
                        host_location = self._file_system.JoinPath(
                            [scan_location, directory_entry.name]
                        )
                        if is_mounted:
                            mounted_location = self._file_system.JoinPath(
                                [path_spec_location, directory_entry.name]
                            )
                            child_path_spec = os_path_spec.OSPathSpec(
                                location=mounted_location,
                                parent=self.path_spec.parent,
                            )
                        else:
                            child_path_spec = os_path_spec.OSPathSpec(
                                location=host_location
                            )
                        yield child_path_spec, host_location

            # Note that PermissionError needs to be defined before OSError.
            except PermissionError as exception:
                raise errors.AccessError(
                    (
                        f"Access to directory: {scan_location:s} denied with error: "
                        f"{exception!s}"
                    )
                )

            except OSError as exception:
                raise errors.BackEndError(
                    (
                        f"Unable to list directory: {scan_location:s} with error: "
                        f"{exception!s}"
                    )
                )

    def GetEntryWithLocationByName(self, name, case_sensitive=True):
        """Retrieves a single matching child entry without stat-ing siblings.

        Args:
          name (str): name of the child entry.
          case_sensitive (Optional[bool]): True if the name is case sensitive.

        Returns:
          tuple[OSPathSpec, str]: child path specification and host location,
              or None if not available.

        Raises:
          AccessError: if access to the directory was denied.
          BackEndError: if the directory could not be listed.
        """
        separator = self._file_system.PATH_SEPARATOR
        if (
            not name
            or name in (".", "..")
            or "\x00" in name
            or separator in name
            or "/" in name
        ):
            return None

        path_spec_location = getattr(self.path_spec, "location", None)
        is_mounted = bool(
            getattr(self.path_spec, "HasParent", None)
            and self.path_spec.HasParent()
            and self.path_spec.parent.type_indicator == definitions.TYPE_INDICATOR_MOUNT
        )
        if self._resolved_location is not None:
            scan_location = self._resolved_location
        elif is_mounted:
            scan_location = self._file_system.ResolvePathSpec(self.path_spec).location
        else:
            scan_location = path_spec_location

        if scan_location is None:
            return None

        name_lower = name.lower()
        matching_name = None
        try:
            with os.scandir(scan_location) as directory_entries:
                for directory_entry in directory_entries:
                    if directory_entry.name == name:
                        matching_name = directory_entry.name
                        break
                    if (
                        not case_sensitive
                        and matching_name is None
                        and directory_entry.name.lower() == name_lower
                    ):
                        matching_name = directory_entry.name
        except PermissionError as exception:
            raise errors.AccessError(
                (
                    f"Access to directory: {scan_location:s} denied with error: "
                    f"{exception!s}"
                )
            )
        except OSError as exception:
            raise errors.BackEndError(
                (
                    f"Unable to list directory: {scan_location:s} with error: "
                    f"{exception!s}"
                )
            )

        if matching_name is None:
            return None

        host_location = self._file_system.JoinPath([scan_location, matching_name])
        if is_mounted:
            mounted_location = self._file_system.JoinPath(
                [path_spec_location, matching_name]
            )
            child_path_spec = os_path_spec.OSPathSpec(
                location=mounted_location, parent=self.path_spec.parent
            )
        else:
            child_path_spec = os_path_spec.OSPathSpec(location=host_location)
        return child_path_spec, host_location
