"""The TAR file entry implementation."""

import math
import stat

from dfdatetime import posix_time as dfdatetime_posix_time

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import tar_path_spec
from dfvfs.vfs import attribute
from dfvfs.vfs import file_entry
from dfvfs.vfs import tar_directory


class TARFileEntry(file_entry.FileEntry):
    """File system file entry that uses tarfile."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TAR

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        is_root=False,
        is_virtual=False,
        tar_info=None,
    ):
        """Initializes the file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
          is_virtual (Optional[bool]): True if the file entry is a virtual file
              entry emulated by the corresponding file system.
          tar_info (Optional[tarfile.TARInfo]): TAR info.

        Raises:
          BackEndError: when the TAR info is missing in a non-virtual file entry.
        """
        if not is_virtual and tar_info is None:
            tar_info = file_system.GetTARInfoByPathSpec(path_spec)
        if not is_virtual and tar_info is None:
            raise errors.BackEndError("Missing TAR info in non-virtual file entry.")

        super().__init__(
            resolver_context,
            file_system,
            path_spec,
            is_root=is_root,
            is_virtual=is_virtual,
        )
        self._tar_info = tar_info

        if self._is_virtual or self._tar_info.isdir():
            self.entry_type = definitions.FILE_ENTRY_TYPE_DIRECTORY
        elif self._tar_info.isfile():
            self.entry_type = definitions.FILE_ENTRY_TYPE_FILE
        elif self._tar_info.issym() or self._tar_info.islnk():
            self.entry_type = definitions.FILE_ENTRY_TYPE_LINK
        elif self._tar_info.ischr():
            self.entry_type = definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE
        elif self._tar_info.isblk():
            self.entry_type = definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE
        elif self._tar_info.isfifo():
            self.entry_type = definitions.FILE_ENTRY_TYPE_PIPE

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          TARDirectory: a directory.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return tar_directory.TARDirectory(self._file_system, self.path_spec)

    def _GetLink(self):
        """Retrieves the link.

        Returns:
          str: link.
        """
        if self._link is None:
            self._link = ""
            if self._tar_info:
                self._link = self._tar_info.linkname

        return self._link

    def _GetStatAttribute(self):
        """Retrieves a stat attribute.

        Returns:
          StatAttribute: a stat attribute or None if not available.
        """
        mode = getattr(self._tar_info, "mode", None)
        stat_attribute = attribute.StatAttribute()
        stat_attribute.group_identifier = getattr(self._tar_info, "gid", None)
        stat_attribute.mode = stat.S_IMODE(mode) if mode is not None else None
        stat_attribute.owner_identifier = getattr(self._tar_info, "uid", None)
        stat_attribute.size = getattr(self._tar_info, "size", None)
        stat_attribute.type = self.entry_type

        return stat_attribute

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          TARFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            for path_spec in self._directory.entries:
                location = getattr(path_spec, "location", None)
                if location is None:
                    continue

                tar_info = self._file_system.GetTARInfoByPathSpec(path_spec)
                kwargs = {}
                if tar_info is not None:
                    kwargs["tar_info"] = tar_info
                else:
                    kwargs["is_virtual"] = True

                yield TARFileEntry(
                    self._resolver_context, self._file_system, path_spec, **kwargs
                )

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        timestamp = getattr(self._tar_info, "mtime", None)
        if timestamp is None:
            return None

        if isinstance(timestamp, float):
            if not math.isfinite(timestamp):
                return None

            if timestamp.is_integer():
                return dfdatetime_posix_time.PosixTime(timestamp=int(timestamp))

            timestamp_ns = round(timestamp * 1000000000)
            return dfdatetime_posix_time.PosixTimeInNanoseconds(timestamp=timestamp_ns)

        return dfdatetime_posix_time.PosixTime(timestamp=timestamp)

    @property
    def name(self):
        """str: name of the file entry, which does not include the full path."""
        if self._is_root:
            return ""

        path = getattr(self.path_spec, "location", None)
        if path is not None and not isinstance(path, str):
            try:
                path = path.decode(self._file_system.encoding)
            except UnicodeDecodeError:
                path = None

        if path is None:
            return None

        normalized_path = self._file_system.NormalizeLocation(path)
        if normalized_path is not None:
            path = normalized_path

        return self._file_system.BasenamePath(path)

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        return getattr(self._tar_info, "size", None)

    def GetLinkedFileEntry(self):
        """Retrieves the linked file entry, for example for a symbolic link.

        Returns:
          TARFileEntry: linked file entry or None if not available.
        """
        if not self.IsLink():
            return None

        link = self._GetLink()
        if not link:
            return None

        if self._tar_info and self._tar_info.islnk():
            separator = self._file_system.PATH_SEPARATOR
            stripped_link = link.lstrip(separator)
            resolved_link = self._file_system.NormalizeLocation(
                f"{separator:s}{stripped_link:s}"
            )
        else:
            resolved_link = self._ResolveSymbolicLinkTarget(link)

        if not resolved_link:
            return None

        parent_path_spec = getattr(self.path_spec, "parent", None)
        path_spec = tar_path_spec.TARPathSpec(
            location=resolved_link, parent=parent_path_spec
        )
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetParentFileEntry(self):
        """Retrieves the parent file entry.

        Returns:
          TARFileEntry: parent file entry or None.
        """
        if self._is_root:
            return None

        location = getattr(self.path_spec, "location", None)
        if location is not None and not isinstance(location, str):
            try:
                location = location.decode(self._file_system.encoding)
            except UnicodeDecodeError:
                location = None

        if location is None:
            return None

        normalized_location = self._file_system.NormalizeLocation(location)
        if normalized_location is not None:
            location = normalized_location

        parent_location = self._file_system.DirnamePath(location)
        if parent_location is None:
            return None

        if parent_location == "":
            parent_location = self._file_system.PATH_SEPARATOR

        parent_path_spec = getattr(self.path_spec, "parent", None)
        path_spec = tar_path_spec.TARPathSpec(
            location=parent_location, parent=parent_path_spec
        )
        parent_entry = self._file_system.GetFileEntryByPathSpec(path_spec)
        if (
            parent_entry is not None
            and not parent_entry.IsDirectory()
            and parent_location != self._file_system.PATH_SEPARATOR
        ):
            directory_location = (
                f"{parent_location:s}{self._file_system.PATH_SEPARATOR:s}"
            )
            directory_path_spec = tar_path_spec.TARPathSpec(
                location=directory_location, parent=parent_path_spec
            )
            directory_entry = self._file_system.GetFileEntryByPathSpec(
                directory_path_spec
            )
            if directory_entry is not None:
                return directory_entry

        return parent_entry

    def GetSubFileEntryByName(self, name, case_sensitive=True):
        """Retrieves a sub file entry by name.

        Args:
          name (str): name of the file entry.
          case_sensitive (Optional[bool]): True if the name is case sensitive.

        Returns:
          TARFileEntry: a file entry or None if not available.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return self._file_system.GetSubFileEntryByName(
            self.path_spec, name, case_sensitive=case_sensitive
        )

    def GetTARInfo(self):
        """Retrieves the TAR info.

        Returns:
          tarfile.TARInfo: TAR info or None if it does not exist.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        if not self._tar_info:
            self._tar_info = self._file_system.GetTARInfoByPathSpec(self.path_spec)

        return self._tar_info
