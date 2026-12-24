"""The CPIO archive file system implementation."""

import stat

from dfvfs.lib import cpio
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import cpio_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import cpio_file_entry
from dfvfs.vfs import file_system


class CPIOFileSystem(file_system.ArchiveFileSystem):
    """CPIO archive file system."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_CPIO

    _FILE_ENTRY_CLASS = cpio_file_entry.CPIOFileEntry
    _FILE_ENTRY_MEMBER_ARGUMENT = "cpio_archive_file_entry"
    _PATH_SPEC_CLASS = cpio_path_spec.CPIOPathSpec

    def __init__(self, resolver_context, path_spec, encoding="utf-8"):
        """Initializes a CPIO archive file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
          encoding (Optional[str]): file entry name encoding.
        """
        super().__init__(resolver_context, path_spec, encoding=encoding)
        self._cpio_archive_file = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._ClearArchiveIndex()
        self._cpio_archive_file.Close()
        self._cpio_archive_file = None
        self._file_object = None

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

        cpio_archive_file = cpio.CPIOArchiveFile(encoding=self.encoding)
        cpio_archive_file.Open(file_object)

        children_by_directory = {}
        directory_paths = set()
        members_by_path = {}

        for archive_file_entry in cpio_archive_file.GetFileEntries():
            path = archive_file_entry.path
            if not path:
                continue

            is_directory = stat.S_ISDIR(getattr(archive_file_entry, "mode", 0)) or (
                path.endswith("/")
            )
            self._IndexArchiveMember(
                children_by_directory,
                directory_paths,
                members_by_path,
                path,
                archive_file_entry,
                is_directory,
                lambda member: stat.S_ISDIR(getattr(member, "mode", 0)),
            )

        self._children_by_directory = {
            directory_path: list(children.values())
            for directory_path, children in children_by_directory.items()
        }
        self._cpio_archive_file = cpio_archive_file
        self._directory_paths = directory_paths
        self._members_by_path = members_by_path
        self._file_object = file_object

    @classmethod
    def _IsArchiveMemberDirectory(cls, member):
        """Determines if a CPIO member represents a directory.

        Args:
          member (CPIOArchiveFileEntry): CPIO archive file entry.

        Returns:
          bool: True if the CPIO entry represents a directory.
        """
        return stat.S_ISDIR(getattr(member, "mode", 0))

    def GetCPIOArchiveFile(self):
        """Retrieves the CPIO archive file.

        Returns:
          CPIOArchiveFile: a CPIO archive file.
        """
        return self._cpio_archive_file

    def GetCPIOArchiveFileEntryByPathSpec(self, path_spec):
        """Retrieves the CPIO archive file entry for a path specification.

        Args:
          path_spec (PathSpec): a path specification.

        Returns:
          CPIOArchiveFileEntry: CPIO archive file entry or None if not available.

        Raises:
          PathSpecError: if the path specification is incorrect.
        """
        location = getattr(path_spec, "location", None)
        if location is None:
            raise errors.PathSpecError("Path specification missing location.")

        if not location.startswith(self.LOCATION_ROOT):
            raise errors.PathSpecError("Invalid location in path specification.")

        return self._GetArchiveMemberByLocation(location)
