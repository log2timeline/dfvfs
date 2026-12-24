"""The operating system file system implementation."""

import os
import platform

import pysmdev

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import os_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import os_file_entry


class OSFileSystem(file_system.FileSystem):
    """File system that uses the operating system."""

    if platform.system() == "Windows":
        PATH_SEPARATOR = "\\"
    else:
        PATH_SEPARATOR = "/"

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OS

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        return

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification with parent.")

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          bool: True if the file entry exists, false otherwise.
        """
        try:
            resolved_path_spec = self.ResolvePathSpec(path_spec)
        except (errors.AccessError, errors.MountPointError, errors.PathSpecError):
            return False

        location = getattr(resolved_path_spec, "location", None)

        if not self._IsValidLocation(location):
            return False

        is_device = False
        if platform.system() == "Windows":
            # Note that os.path.exists() returns False for Windows device files so
            # instead use libsmdev to do the check.
            try:
                is_device = pysmdev.check_device(location)
            except OSError as exception:
                # Since pysmdev will raise OSError when it has no access to the device
                # we check if the exception message contains ' access denied ' and
                # set is_device to True.
                is_device = bool(" access denied " in str(exception))

        # Note that os.path.exists() returns False for broken symbolic links hence
        # an additional check using os.path.islink() is necessary.
        return is_device or os.path.exists(location) or os.path.islink(location)

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          OSFileEntry: a file entry or None if not available.
        """
        location = getattr(path_spec, "location", None)
        if location is not None and not self._IsValidLocation(location):
            return None

        is_mounted = bool(
            getattr(path_spec, "HasParent", None)
            and path_spec.HasParent()
            and path_spec.parent.type_indicator == definitions.TYPE_INDICATOR_MOUNT
        )
        resolved_path_spec = self.ResolvePathSpec(path_spec)
        if not self.FileEntryExistsByPathSpec(resolved_path_spec):
            return None

        if is_mounted:
            mount_root_spec = resolver.Resolver.ResolveMountPoint(
                path_spec.parent, resolver_context=self._resolver_context
            )
            resolved_mount_path = resolver.Resolver.ResolveRealPath(
                mount_root_spec.location
            )
            relative_path = os.path.relpath(
                resolved_path_spec.location, resolved_mount_path
            )
            if relative_path == ".":
                canonical_location = self.PATH_SEPARATOR
                is_root = True
            else:
                canonical_location = self.JoinPath(relative_path.split(os.path.sep))
                is_root = False

            canonical_path_spec = os_path_spec.OSPathSpec(
                location=canonical_location, parent=path_spec.parent
            )
            return os_file_entry.OSFileEntry(
                self._resolver_context,
                self,
                canonical_path_spec,
                is_root=is_root,
                resolved_location=resolved_path_spec.location,
            )

        location = getattr(resolved_path_spec, "location", None)
        normalized_location = os.path.normpath(location) if location else ""
        is_root = bool(
            normalized_location
            and os.path.dirname(normalized_location) == normalized_location
        )
        return os_file_entry.OSFileEntry(
            self._resolver_context, self, resolved_path_spec, is_root=is_root
        )

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          OSFileEntry: a file entry or None if not available.
        """
        if platform.system() == "Windows":
            # Return the root with the drive letter of the volume the current
            # working directory is on.
            location = os.getcwd()
            location, _, _ = location.partition("\\")
            location = f"{location:s}\\"
        else:
            location = "/"

        if not os.path.exists(location):
            return None

        path_spec = os_path_spec.OSPathSpec(location=location)
        return os_file_entry.OSFileEntry(
            self._resolver_context, self, path_spec, is_root=True
        )

    def JoinPath(self, path_segments):
        """Joins the path segments into a path.

        Args:
          path_segments (list[str]): path segments, where None and empty path
              segments are ignored.

        Returns:
          str: joined path segments prefixed with the path separator.
        """
        # Remove None and empty path segments. This also makes a copy so we do not
        # mutate the caller's list on Windows.
        path_segments = [segment for segment in path_segments if segment]

        # For paths on Windows we need to make sure to handle the first path
        # segment correctly.
        first_path_segment = None

        if path_segments and platform.system() == "Windows":
            # Check if the first path segment contains a "special" path definition.
            first_path_segment = path_segments[0]
            first_path_segment_length = len(first_path_segment)
            first_path_segment_prefix = None

            # In case the path start with: \\.\C:\
            if (
                first_path_segment_length >= 7
                and first_path_segment.startswith("\\\\.\\")
                and first_path_segment[5:7] == ":\\"
            ):
                first_path_segment_prefix = first_path_segment[4:6]
                first_path_segment = first_path_segment[6:]

            # In case the path start with: \\.\ or \\?\
            elif first_path_segment_length >= 4 and first_path_segment[:4] in [
                "\\\\.\\",
                "\\\\?\\",
            ]:
                first_path_segment_prefix = first_path_segment[:4]
                first_path_segment = first_path_segment[4:]

            # In case the path start with: C:
            elif first_path_segment_length >= 2 and first_path_segment[1] == ":":
                first_path_segment_prefix = first_path_segment[:2]
                first_path_segment = first_path_segment[2:]

            # In case the path start with: \\server\share (UNC).
            elif first_path_segment.startswith("\\\\"):
                prefix, _, remainder = first_path_segment[2:].partition(
                    self.PATH_SEPARATOR
                )

                first_path_segment_prefix = f"\\\\{prefix:s}"
                first_path_segment = f"\\{remainder:s}"

            if first_path_segment_prefix:
                first_path_segment, _, remainder = first_path_segment.partition(
                    self.PATH_SEPARATOR
                )

                if not remainder:
                    _ = path_segments.pop(0)
                else:
                    path_segments[0] = remainder

                first_path_segment = "".join(
                    [first_path_segment_prefix, first_path_segment]
                )

            else:
                first_path_segment = None

        # We are not using os.path.join() here since it will not remove all
        # variations of successive path separators.

        # Split all the path segments based on the path (segment) separator.
        path_segments = [
            segment.split(self.PATH_SEPARATOR) for segment in path_segments
        ]

        # Flatten the sublists into one list.
        path_segments = [element for sublist in path_segments for element in sublist]

        # Remove empty path segments.
        path_segments = list(filter(None, path_segments))

        if first_path_segment is None:
            path = "".join(
                [self.PATH_SEPARATOR, self.PATH_SEPARATOR.join(path_segments)]
            )
        else:
            path = first_path_segment
            if path_segments:
                separator = (
                    "" if path.endswith(self.PATH_SEPARATOR) else self.PATH_SEPARATOR
                )
                path = "".join(
                    [path, separator, self.PATH_SEPARATOR.join(path_segments)]
                )

        return path

    def ResolvePathSpec(self, path_spec):
        """Resolves a mounted OS path specification to its target OS path spec.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          PathSpec: resolved path specification.
        """
        if (
            getattr(path_spec, "HasParent", None)
            and path_spec.HasParent()
            and path_spec.parent.type_indicator == definitions.TYPE_INDICATOR_MOUNT
        ):
            return resolver.Resolver.ResolveMountPoint(
                path_spec, resolver_context=self._resolver_context
            )

        return path_spec
