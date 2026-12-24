"""The fake file entry implementation."""

from dfdatetime import fake_time as dfdatetime_fake_time

from dfvfs.file_io import fake_file_io
from dfvfs.lib import definitions
from dfvfs.path import fake_path_spec
from dfvfs.vfs import fake_directory
from dfvfs.vfs import file_entry


class FakeFileEntry(file_entry.FileEntry):
    """Fake file system file entry."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_FAKE

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        file_entry_type=None,
        is_root=False,
    ):
        """Initializes a file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          file_entry_type (Optional[str]): file entry type.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
        """
        super().__init__(
            resolver_context, file_system, path_spec, is_root=is_root, is_virtual=True
        )
        self._date_time = dfdatetime_fake_time.FakeTime()
        self._name = None
        self.entry_type = file_entry_type

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          FakeDirectory: a directory.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return fake_directory.FakeDirectory(self._file_system, self.path_spec)

    def _GetLink(self):
        """Retrieves the link.

        Returns:
          str: full path of the linked file entry.
        """
        if self._link is None:
            self._link = ""

            location = getattr(self.path_spec, "location", None)
            if location is None:
                return self._link

            self._link = self._file_system.GetDataByPath(location)

        return self._link

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          FakeFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            for path_spec in self._directory.entries:
                yield self._file_system.GetFileEntryByPathSpec(path_spec)

    @property
    def access_time(self):
        """dfdatetime.DateTimeValues: access time or None if not available."""
        return self._date_time

    @property
    def change_time(self):
        """dfdatetime.DateTimeValues: change time or None if not available."""
        return self._date_time

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        return self._date_time

    @property
    def name(self):
        """str: name of the file entry, without the full path."""
        if self._name is None:
            location = getattr(self.path_spec, "location", None)
            if location is not None:
                self._name = self._file_system.BasenamePath(location)
        return self._name

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        size = None

        location = getattr(self.path_spec, "location", None)
        if location:
            file_data = self._file_system.GetDataByPath(location)
            if file_data is not None:
                size = len(file_data)

        return size

    def GetFileObject(self, data_stream_name=""):
        """Retrieves a file-like object of a specific data stream.

        Args:
          data_stream_name (Optional[str]): name of the data stream, where an empty
              string represents the default data stream.

        Returns:
          FakeFileIO: a file-like object or None if not available.

        Raises:
          OSError: if the file entry is not a file.
        """
        if not self.IsFile():
            raise OSError("Cannot open non-file.")

        if data_stream_name:
            return None

        location = getattr(self.path_spec, "location", None)
        if location is None:
            return None

        file_data = self._file_system.GetDataByPath(location)
        if file_data is None:
            file_data = b""
        file_object = fake_file_io.FakeFile(
            self._resolver_context, self.path_spec, file_data
        )
        file_object.Open()
        return file_object

    def GetLinkedFileEntry(self):
        """Retrieves the linked file entry, for example for a symbolic link.

        Returns:
          FakeFileEntry: linked file entry or None if not available.
        """
        if not self.IsLink():
            return None

        link = self._GetLink()
        if not link or not isinstance(link, str):
            return None

        resolved_link = self._ResolveSymbolicLinkTarget(link)
        if not resolved_link:
            return None

        path_spec = fake_path_spec.FakePathSpec(location=resolved_link)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetParentFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          FakeFileEntry: parent file entry or None if not available.
        """
        location = getattr(self.path_spec, "location", None)
        if location is None:
            return None

        parent_location = self._file_system.DirnamePath(location)
        if parent_location is None:
            return None

        if parent_location == "":
            parent_location = self._file_system.PATH_SEPARATOR

        path_spec = fake_path_spec.FakePathSpec(location=parent_location)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetSubFileEntryByName(self, name, case_sensitive=True):
        """Retrieves a sub file entry by name.

        Args:
          name (str): name of the file entry.
          case_sensitive (Optional[bool]): True if the name is case sensitive.

        Returns:
          FakeFileEntry: a file entry or None if not available.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        location = getattr(self.path_spec, "location", None)
        separator = self._file_system.PATH_SEPARATOR
        if (
            location is not None
            and name
            and name not in (".", "..")
            and separator not in name
        ):
            child_path = self._file_system.JoinPath([location, name])
            sub_file_entry = self._file_system.GetFileEntryByPath(child_path)
            if sub_file_entry is not None:
                return sub_file_entry
            if case_sensitive:
                return None

        return super().GetSubFileEntryByName(name, case_sensitive=case_sensitive)
