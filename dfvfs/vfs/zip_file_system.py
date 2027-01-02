"""The ZIP file system implementation."""

import zipfile

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import zip_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import zip_file_entry


class ZipFileSystem(file_system.ArchiveFileSystem):
    """File system that uses zipfile."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ZIP

    _FILE_ENTRY_CLASS = zip_file_entry.ZipFileEntry
    _FILE_ENTRY_MEMBER_ARGUMENT = "zip_info"
    _PATH_SPEC_CLASS = zip_path_spec.ZipPathSpec

    def __init__(self, resolver_context, path_spec, encoding="utf-8"):
        """Initializes a ZIP file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
          encoding (Optional[str]): file entry name encoding.
        """
        super().__init__(resolver_context, path_spec, encoding=encoding)
        self._zip_file = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._ClearArchiveIndex()
        self._zip_file.close()
        self._zip_file = None
        self._file_object = None

    def _GetZipInfoByLocation(self, location, archive_path=None):
        """Retrieves the ZIP info for a normalized location.

        Args:
          location (str): path location starting with '/'.
          archive_path (Optional[str]): path as stored in the ZIP archive.

        Returns:
          zipfile.ZipInfo: ZIP info or None if not available.
        """
        return self._GetArchiveMemberByLocation(location, archive_path=archive_path)

    @classmethod
    def _IsArchiveMemberDirectory(cls, member):
        """Determines if a ZIP member represents a directory.

        Args:
          member (zipfile.ZipInfo): ZIP info member.

        Returns:
          bool: True if the ZIP info represents a directory.
        """
        return member.is_dir()

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          BackEndError: if the file system could not be opened.
          OSError: if the file system could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )
        try:
            # pylint: disable=consider-using-with
            zip_file = zipfile.ZipFile(file_object, "r")
        except zipfile.BadZipFile as exception:
            raise errors.BackEndError(exception)

        self._file_object = file_object
        self._zip_file = zip_file

        children_by_directory = {}
        directory_paths = set()
        members_by_archive_path = {}
        members_by_path = {}

        for zip_info in self._zip_file.infolist():
            name = getattr(zip_info, "filename", None)
            if name is not None and not isinstance(name, str):
                try:
                    name = name.decode(self.encoding)
                except UnicodeDecodeError:
                    name = None

            if not name:
                continue

            is_directory = zip_info.is_dir() or name.endswith("/")
            self._IndexArchiveMember(
                children_by_directory,
                directory_paths,
                members_by_path,
                name,
                zip_info,
                is_directory,
                self._IsArchiveMemberDirectory,
                members_by_archive_path=members_by_archive_path,
            )

        self._FinalizeArchiveIndex(
            children_by_directory,
            directory_paths,
            members_by_path,
            trailing_slash_for_directories=True,
            members_by_archive_path=members_by_archive_path,
        )

    def GetZipFile(self):
        """Retrieves the ZIP file object.

        Returns:
          zipfile.ZipFile: a ZIP file object or None.
        """
        return self._zip_file

    def GetZipInfoByPathSpec(self, path_spec):
        """Retrieves the ZIP info for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          zipfile.ZipInfo: a ZIP info object or None if not available.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        location = getattr(path_spec, "location", None)
        if location is None:
            raise errors.PathSpecError("Path specification missing location.")

        if not isinstance(location, str) or not location.startswith(self.LOCATION_ROOT):
            raise errors.PathSpecError("Invalid location in path specification.")

        if len(location) == 1:
            return None

        archive_path = getattr(path_spec, "archive_path", None)
        return self._GetZipInfoByLocation(location, archive_path=archive_path)
