"""The TAR file system implementation."""

import os
import tarfile

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import tar_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import tar_file_entry


class TARFileSystem(file_system.ArchiveFileSystem):
    """File system that uses tarfile."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TAR

    _FILE_ENTRY_CLASS = tar_file_entry.TARFileEntry
    _FILE_ENTRY_MEMBER_ARGUMENT = "tar_info"
    _PATH_SPEC_CLASS = tar_path_spec.TARPathSpec

    def __init__(self, resolver_context, path_spec, encoding="utf-8"):
        """Initializes a TAR file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): path specification.
          encoding (Optional[str]): file entry name encoding.
        """
        super().__init__(resolver_context, path_spec, encoding=encoding)
        self._tar_file = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._ClearArchiveIndex()
        self._tar_file.close()
        self._tar_file = None
        self._file_object = None

    def _GetTARInfoByLocation(self, location, archive_path=None):
        """Retrieves the TAR info for a normalized location.

        Args:
          location (str): path location starting with '/'.
          archive_path (Optional[str]): path as stored in the TAR archive.

        Returns:
          tarfile.TarInfo: TAR info or None if not available.
        """
        return self._GetArchiveMemberByLocation(location, archive_path=archive_path)

    @classmethod
    def _IsArchiveMemberDirectory(cls, member):
        """Determines if a TAR member represents a directory.

        Args:
          member (tarfile.TarInfo): TAR info member.

        Returns:
          bool: True if the TAR info represents a directory.
        """
        return member.isdir()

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
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

        # Set the file offset to 0 because tarfile.open() does not.
        file_object.seek(0, os.SEEK_SET)

        # Explicitly tell tarfile not to use compression. Compression should be
        # handled by the file-like object.
        try:
            # pylint: disable=consider-using-with
            tar_file = tarfile.open(
                mode="r:", fileobj=file_object, encoding=self.encoding
            )
        except tarfile.ReadError as exception:
            raise OSError(exception)

        children_by_directory = {}
        directory_paths = set()
        members_by_archive_path = {}
        members_by_path = {}

        try:
            tar_members = tar_file.getmembers()
        except (EOFError, tarfile.ReadError) as exception:
            tar_file.close()
            raise OSError(exception)

        for tar_info in tar_members:
            name = tar_info.name
            if not name:
                continue

            is_directory = tar_info.isdir()
            self._IndexArchiveMember(
                children_by_directory,
                directory_paths,
                members_by_path,
                name,
                tar_info,
                is_directory,
                self._IsArchiveMemberDirectory,
                members_by_archive_path=members_by_archive_path,
            )

        self._file_object = file_object
        self._tar_file = tar_file
        self._FinalizeArchiveIndex(
            children_by_directory,
            directory_paths,
            members_by_path,
            members_by_archive_path=members_by_archive_path,
        )

    def GetTARFile(self):
        """Retrieves the TAR file.

        Returns:
          tarfile.TARFile: TAR file.
        """
        return self._tar_file

    def GetTARInfoByPathSpec(self, path_spec):
        """Retrieves the TAR info for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          tarfile.TARInfo: TAR info or None if it does not exist.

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
        return self._GetTARInfoByLocation(location, archive_path=archive_path)
