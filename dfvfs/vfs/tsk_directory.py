"""The SleuthKit (TSK) directory implementation."""

import pytsk3

from dfvfs.lib import errors
from dfvfs.path import tsk_path_spec
from dfvfs.vfs import directory
from dfvfs.vfs import file_system as vfs_file_system


class TSKDirectory(directory.Directory):
    """File system directory that uses pytsk3."""

    def __init__(self, file_system, path_spec, inode=None):
        """Initializes a directory.

        Args:
          file_system (FileSystem): file system.
          path_spec (PathSpec): path specification.
          inode (Optional[int]): inode number of the directory.
        """
        super().__init__(file_system, path_spec)
        self._inode = inode

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          TSKPathSpec: a path specification.

        Raises:
          BackEndError: if pytsk3 cannot open the directory.
        """
        for path_spec, _ in self.GetEntriesWithTSKFile():
            yield path_spec

    def GetEntriesWithTSKFile(self):
        """Retrieves directory entries together with their TSK file objects.

        The pytsk3.File objects are already opened while enumerating the directory
        and can be used to create file entries without opening the file again.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          tuple[TSKPathSpec, pytsk3.File]: a path specification and the TSK file
              of the directory entry.

        Raises:
          BackEndError: if pytsk3 cannot open the directory.
        """
        # Opening a file by inode number is faster than opening a file
        # by location.
        inode = self._inode
        if inode is None:
            inode = getattr(self.path_spec, "inode", None)
        location = getattr(self.path_spec, "location", None)

        fs_info = self._file_system.GetFsInfo()
        tsk_directory = None

        try:
            if inode is not None:
                # pylint: disable=protected-access
                maximum_inode = getattr(
                    self._file_system, "_MAXIMUM_INODE", 0xFFFFFFFFFFFFFFFF
                )
                if not vfs_file_system.FileSystem._IsValidIdentifier(
                    inode, maximum_inode
                ):
                    raise errors.BackEndError(
                        f"Unable to open directory with invalid inode: {inode!r}"
                    )
                tsk_directory = fs_info.open_dir(inode=inode)
            elif location is not None:
                # pylint: disable=protected-access
                if not vfs_file_system.FileSystem._IsValidLocation(location):
                    raise errors.BackEndError(
                        f"Unable to open directory with invalid location: {location!r}"
                    )
                tsk_directory = fs_info.open_dir(path=location)

        except (OSError, OverflowError) as exception:
            raise errors.BackEndError(
                f"Unable to open directory with error: {exception!s}"
            )

        if tsk_directory:
            for tsk_directory_entry in tsk_directory:
                # Note that because pytsk3.Directory does not explicitly define info
                # we need to check if the attribute exists and has a value other
                # than None.
                if getattr(tsk_directory_entry, "info", None) is None:
                    continue

                # Note that because pytsk3.TSK_FS_FILE does not explicitly define
                # fs_info we need to check if the attribute exists and has a value
                # other than None.
                if getattr(tsk_directory_entry.info, "fs_info", None) is None:
                    continue

                # Note that because pytsk3.TSK_FS_FILE does not explicitly define meta
                # we need to check if the attribute exists and has a value other
                # than None.
                if getattr(tsk_directory_entry.info, "meta", None) is None:
                    # Most directory entries will have an "inode" but not all, such as
                    # previously deleted files. Currently directory entries without
                    # a pytsk3.TSK_FS_META object are ignored.
                    continue

                # Note that because pytsk3.TSK_FS_META does not explicitly define addr
                # we need to check if the attribute exists.
                if not hasattr(tsk_directory_entry.info.meta, "addr"):
                    continue

                directory_entry_inode = tsk_directory_entry.info.meta.addr
                directory_entry = None

                # Ignore references to self.
                if directory_entry_inode == inode:
                    continue

                # On non-NTFS file systems ignore inode 0.
                if directory_entry_inode == 0 and not self._file_system.IsNTFS():
                    continue

                # Note that because pytsk3.TSK_FS_FILE does not explicitly define name
                # we need to check if the attribute exists and has a value other
                # than None.
                if getattr(tsk_directory_entry.info, "name", None) is not None:
                    # Ignore file entries marked as "unallocated".
                    flags = getattr(tsk_directory_entry.info.name, "flags", 0)
                    if int(flags) & pytsk3.TSK_FS_NAME_FLAG_UNALLOC:
                        continue

                    directory_entry = getattr(
                        tsk_directory_entry.info.name, "name", b""
                    )
                    if not isinstance(directory_entry, bytes):
                        continue

                    try:
                        # pytsk3 returns an UTF-8 encoded byte string.
                        directory_entry = directory_entry.decode("utf8")
                    except UnicodeError:
                        # Continue here since we cannot represent the directory entry.
                        continue

                    if directory_entry:
                        # Ignore references to self or parent.
                        if directory_entry in [".", ".."]:
                            continue

                        if location is None:
                            directory_entry = None
                        elif location == self._file_system.PATH_SEPARATOR:
                            directory_entry = self._file_system.JoinPath(
                                [directory_entry]
                            )
                        else:
                            directory_entry = self._file_system.JoinPath(
                                [location, directory_entry]
                            )
                    else:
                        directory_entry = None

                path_spec = tsk_path_spec.TSKPathSpec(
                    inode=directory_entry_inode,
                    location=directory_entry,
                    parent=self.path_spec.parent,
                )
                yield path_spec, tsk_directory_entry
