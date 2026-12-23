"""The operating system file entry implementation."""

import math
import os
import platform
import stat
import sys

import pysmdev

try:
    import xattr
except ImportError:
    xattr = None

from dfdatetime import posix_time as dfdatetime_posix_time

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import os_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import attribute
from dfvfs.vfs import file_entry
from dfvfs.vfs import os_attribute
from dfvfs.vfs import os_directory


class OSFileEntry(file_entry.FileEntry):
    """File system file entry that uses os."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OS

    _OS_IS_WINDOWS = platform.system() == "Windows"
    _PY_3_11_AND_EARLIER = bool(tuple(sys.version_info[0:2]) <= (3, 11))

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        is_root=False,
        resolved_location=None,
    ):
        """Initializes a file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
          resolved_location (Optional[str]): resolved host filesystem path
              when path_spec is mounted.
        """
        is_mounted = bool(
            getattr(path_spec, "HasParent", None)
            and path_spec.HasParent()
            and path_spec.parent.type_indicator == definitions.TYPE_INDICATOR_MOUNT
        )
        if resolved_location is not None:
            location = resolved_location
        elif is_mounted:
            location = resolver.Resolver.ResolveMountPoint(
                path_spec, resolver_context=resolver_context
            ).location
        else:
            location = getattr(path_spec, "location", None)

        # Windows does not support running os.stat on device files so we use
        # libsmdev to do an initial check.
        is_windows_device = False
        if self._OS_IS_WINDOWS and location:
            try:
                # pylint: disable=no-member
                is_windows_device = pysmdev.check_device(location)
            except OSError:
                pass

        lookup_location = location
        if not self._OS_IS_WINDOWS and location:
            stripped_location = location.rstrip(file_system.PATH_SEPARATOR)
            if stripped_location:
                lookup_location = stripped_location

        stat_info = None
        if not is_windows_device and lookup_location:
            # We are only catching OSError. However on the Windows platform
            # a WindowsError can be raised as well. We are not catching that since
            # that error does not exist on non-Windows platforms.
            try:
                stat_info = os.lstat(lookup_location)
            except OSError:
                stat_info = None

        super().__init__(
            resolver_context, file_system, path_spec, is_root=is_root, is_virtual=False
        )
        self._is_mounted = is_mounted
        self._is_windows_device = is_windows_device
        self._location = location
        self._lookup_location = lookup_location
        self._name = None
        self._stat_info = stat_info

        if is_windows_device:
            self.entry_type = definitions.FILE_ENTRY_TYPE_DEVICE

        elif stat_info:
            # On Windows, reparse points / junctions may need os.path.islink().
            is_link = self._OS_IS_WINDOWS and os.path.islink(location)

            # The stat info member st_mode can have multiple types, for example
            # LINK and DIRECTORY in case of a symbolic link to a directory.
            # dfVFS currently only supports one type so we need to check
            # for LINK first.
            if stat.S_ISLNK(stat_info.st_mode) or is_link:
                self.entry_type = definitions.FILE_ENTRY_TYPE_LINK
            elif stat.S_ISREG(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_FILE
            elif stat.S_ISDIR(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_DIRECTORY
            elif stat.S_ISCHR(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE
            elif stat.S_ISBLK(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE
            elif stat.S_ISFIFO(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_PIPE
            elif stat.S_ISSOCK(stat_info.st_mode):
                self.entry_type = definitions.FILE_ENTRY_TYPE_SOCKET

    def _GetAttributes(self):
        """Retrieves the attributes.

        Returns:
          list[Attribute]: attributes.
        """
        if self._attributes is None:
            self._attributes = []

            if xattr and self._lookup_location:
                try:
                    attribute_names = list(
                        xattr.listxattr(self._lookup_location, symlink=True)
                    )
                except OSError:
                    attribute_names = []

                for name in attribute_names:
                    if isinstance(name, bytes):
                        name = os.fsdecode(name)

                    try:
                        extended_attribute = os_attribute.OSExtendedAttribute(
                            self._lookup_location, name
                        )
                        self._attributes.append(extended_attribute)
                    except OSError:
                        pass

        return self._attributes

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          OSDirectory: a directory.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return os_directory.OSDirectory(
            self._file_system, self.path_spec, resolved_location=self._location
        )

    @classmethod
    def _ResolveRealPath(cls, path):
        """Resolves a path, following symlinks before applying '..' segments.

        On Windows, os.path.realpath() calls normpath() first, which lexically
        collapses '<symlink>/..' before resolving '<symlink>'. Resolving
        incrementally around '..' segments preserves symlink traversal order.

        Args:
          path (str): filesystem path.

        Returns:
          str: resolved filesystem path.
        """
        if not cls._OS_IS_WINDOWS:
            return os.path.realpath(path)

        normalized_path = path
        if os.path.altsep:
            normalized_path = normalized_path.replace(os.path.altsep, os.path.sep)

        drive, tail = os.path.splitdrive(normalized_path)
        if tail.startswith(os.path.sep):
            current_path = (
                f"{drive:s}{os.path.sep:s}" if drive else os.path.realpath(os.path.sep)
            )
            tail = tail.lstrip(os.path.sep)
        elif drive:
            current_path = os.path.realpath(f"{drive:s}.")
        else:
            current_path = os.path.realpath(".")

        for component in tail.split(os.path.sep):
            if not component or component == ".":
                continue
            if component == "..":
                current_path = os.path.dirname(os.path.realpath(current_path))
            else:
                current_path = os.path.join(current_path, component)

        return os.path.realpath(current_path)

    def _GetRawLink(self):
        """Retrieves the host-path target of a symbolic link.

        Returns:
          str: host path of the linked file entry or empty string.
        """
        if self._location is None or not self.IsLink():
            return ""

        try:
            link = os.readlink(self._lookup_location)
        except OSError:
            return ""

        link = os.path.join(os.path.dirname(self._lookup_location), link)
        separators = os.path.sep + (os.path.altsep or "")
        stripped_link = link.rstrip(separators)
        if not stripped_link:
            return self._ResolveRealPath(link)

        parent_directory, basename = os.path.split(stripped_link)
        if basename in ("", ".", ".."):
            return self._ResolveRealPath(link)

        resolved_parent = self._ResolveRealPath(parent_directory or ".")
        return os.path.join(resolved_parent, basename)

    def _GetLink(self):
        """Retrieves the link.

        Returns:
          str: full path of the linked file entry.
        """
        if self._link is None:
            raw_link = self._GetRawLink()
            if not raw_link or not self._is_mounted:
                self._link = raw_link
                return self._link

            mount_path_spec = resolver.Resolver.ResolveMountPoint(
                self.path_spec.parent, resolver_context=self._resolver_context
            )
            resolved_mount_path = os.path.realpath(mount_path_spec.location)
            link_target = raw_link
            if os.path.islink(raw_link):
                link_parent = os.path.realpath(os.path.dirname(raw_link))
                link_target = os.path.join(link_parent, os.path.basename(raw_link))
            else:
                link_target = os.path.realpath(raw_link)

            try:
                common_path = os.path.commonpath([resolved_mount_path, link_target])
            except ValueError:
                common_path = ""

            if common_path == resolved_mount_path:
                relative_path = os.path.relpath(link_target, resolved_mount_path)
                if relative_path == ".":
                    self._link = self._file_system.PATH_SEPARATOR
                else:
                    self._link = self._file_system.JoinPath(
                        relative_path.split(os.path.sep)
                    )
            else:
                try:
                    self._link = os.readlink(self._lookup_location)
                except OSError:
                    self._link = ""

        return self._link

    def _GetStatAttribute(self):
        """Retrieves a stat attribute.

        Returns:
          StatAttribute: a stat attribute or None if not available.
        """
        stat_attribute = attribute.StatAttribute()

        if not self._is_windows_device and self._stat_info:
            stat_attribute.group_identifier = self._stat_info.st_gid
            stat_attribute.inode_number = self._stat_info.st_ino
            stat_attribute.mode = stat.S_IMODE(self._stat_info.st_mode)
            stat_attribute.number_of_links = self._stat_info.st_nlink
            stat_attribute.owner_identifier = self._stat_info.st_uid
            stat_attribute.size = self._stat_info.st_size

        stat_attribute.type = self.entry_type

        return stat_attribute

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          OSFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            for path_spec, host_location in self._directory.GetEntriesWithLocations():
                yield OSFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec,
                    resolved_location=host_location,
                )

    @property
    def access_time(self):
        """dfdatetime.DateTimeValues: access time or None if not available."""
        if self._stat_info is None:
            return None

        timestamp = getattr(self._stat_info, "st_atime_ns", None)
        if timestamp is not None:
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp)

        timestamp = int(self._stat_info.st_atime)
        return dfdatetime_posix_time.PosixTime(timestamp=timestamp)

    @property
    def change_time(self):
        """dfdatetime.DateTimeValues: change time or None if not available."""
        if self._stat_info is None:
            return None

        # Per Python os.stat() documentation the value of stat_results.st_ctime
        # contains the creation time on Windows.
        if self._OS_IS_WINDOWS:
            return None

        timestamp = getattr(self._stat_info, "st_ctime_ns", None)
        if timestamp is not None:
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp)

        timestamp = int(self._stat_info.st_ctime)
        return dfdatetime_posix_time.PosixTime(timestamp=timestamp)

    @property
    def creation_time(self):
        """dfdatetime.DateTimeValues: creation time or None if not available."""
        if self._stat_info is None:
            return None

        # Per Python os.stat() documentation the value of stat_results.st_ctime
        # contains the creation time on Windows.
        if self._OS_IS_WINDOWS and self._PY_3_11_AND_EARLIER:
            timestamp = getattr(self._stat_info, "st_ctime_ns", None)
            if timestamp is not None:
                return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp)

            timestamp = int(self._stat_info.st_ctime)
            return dfdatetime_posix_time.PosixTime(timestamp=timestamp)

        timestamp = getattr(self._stat_info, "st_birthtime_ns", None)
        if timestamp is not None:
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp)

        timestamp = getattr(self._stat_info, "st_birthtime", None)
        if timestamp is None:
            return None

        if isinstance(timestamp, float):
            if not math.isfinite(timestamp):
                return None

            if timestamp.is_integer():
                return dfdatetime_posix_time.PosixTime(timestamp=int(timestamp))

            timestamp_ns = round(timestamp * 1000000000)
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp_ns)

        return dfdatetime_posix_time.PosixTime(timestamp=int(timestamp))

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        if self._stat_info is None:
            return None

        timestamp = getattr(self._stat_info, "st_mtime_ns", None)
        if timestamp is not None:
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp)

        timestamp = int(self._stat_info.st_mtime)
        return dfdatetime_posix_time.PosixTime(timestamp=timestamp)

    @property
    def name(self):
        """str: name of the file entry, without the full path."""
        if self._name is None:
            name_location = (
                getattr(self.path_spec, "location", None)
                if self._is_mounted
                else self._location
            )
            if name_location is not None:
                if name_location:
                    name_location = os.path.normpath(name_location)
                self._name = self._file_system.BasenamePath(name_location)
        return self._name

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        if self._is_windows_device or not self._stat_info:
            return None

        return self._stat_info.st_size

    def GetLinkedFileEntry(self):
        """Retrieves the linked file entry, for example for a symbolic link.

        Returns:
          OSFileEntry: linked file entry or None if not available.

        Raises:
          AccessError: if a mounted symbolic link targets a path outside its
              mount point.
        """
        link = self._GetRawLink()
        if not link:
            return None

        if self._is_mounted:
            mount_path_spec = resolver.Resolver.ResolveMountPoint(
                self.path_spec.parent, resolver_context=self._resolver_context
            )
            resolved_mount_path = os.path.realpath(mount_path_spec.location)
            resolved_link = os.path.realpath(link)
            try:
                common_path = os.path.commonpath([resolved_mount_path, resolved_link])
            except ValueError:
                common_path = ""

            if common_path != resolved_mount_path:
                raise errors.AccessError(
                    f"Symbolic link target: {link:s} outside mount point."
                )

            if os.path.islink(link):
                link_parent = os.path.realpath(os.path.dirname(link))
                try:
                    parent_common = os.path.commonpath(
                        [resolved_mount_path, link_parent]
                    )
                except ValueError:
                    parent_common = ""
                if parent_common != resolved_mount_path:
                    raise errors.AccessError(
                        f"Symbolic link target: {link:s} outside mount point."
                    )
                hop_target = os.path.join(link_parent, os.path.basename(link))
                relative_path = os.path.relpath(hop_target, resolved_mount_path)
            else:
                relative_path = os.path.relpath(resolved_link, resolved_mount_path)

            if relative_path == ".":
                mounted_location = self._file_system.PATH_SEPARATOR
            else:
                mounted_location = self._file_system.JoinPath(
                    relative_path.split(os.path.sep)
                )
            path_spec = os_path_spec.OSPathSpec(
                location=mounted_location, parent=self.path_spec.parent
            )
            return self._file_system.GetFileEntryByPathSpec(path_spec)

        path_spec = os_path_spec.OSPathSpec(location=link)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetParentFileEntry(self):
        """Retrieves the parent file entry.

        Returns:
          OSFileEntry: parent file entry or None if not available.
        """
        if self._is_mounted:
            mounted_location = getattr(self.path_spec, "location", None)
            if not mounted_location:
                return None

            normalized_location = os.path.normpath(mounted_location)
            parent_location = os.path.dirname(normalized_location)
            if not parent_location or parent_location == normalized_location:
                return None

            path_spec = os_path_spec.OSPathSpec(
                location=parent_location, parent=self.path_spec.parent
            )
            return self._file_system.GetFileEntryByPathSpec(path_spec)

        if not self._location:
            return None

        location = os.path.normpath(self._location)
        parent_location = os.path.dirname(location)
        if not parent_location or parent_location == location:
            return None

        is_root = os.path.dirname(parent_location) == parent_location
        path_spec = os_path_spec.OSPathSpec(location=parent_location)
        return OSFileEntry(
            self._resolver_context, self._file_system, path_spec, is_root=is_root
        )
