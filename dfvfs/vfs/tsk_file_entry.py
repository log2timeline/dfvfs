"""The SleuthKit (TSK) file entry implementation."""

import copy

import pytsk3

from dfdatetime import definitions as dfdatetime_definitions

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import tsk_time
from dfvfs.path import tsk_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import attribute
from dfvfs.vfs import file_entry
from dfvfs.vfs import tsk_attribute
from dfvfs.vfs import tsk_data_stream
from dfvfs.vfs import tsk_directory


class TSKFileEntry(file_entry.FileEntry):
    """File system file entry that uses pytsk3."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_TSK

    # pytsk3.TSK_FS_TYPE_ENUM is unhashable, preventing a set
    # based lookup, hence lists are used.

    _TSK_EXT_FS_TYPES = [
        pytsk3.TSK_FS_TYPE_EXT2,
        pytsk3.TSK_FS_TYPE_EXT3,
        pytsk3.TSK_FS_TYPE_EXT4,
        pytsk3.TSK_FS_TYPE_EXT_DETECT,
    ]

    _TSK_FAT_FS_TYPES = [
        pytsk3.TSK_FS_TYPE_EXFAT,
        pytsk3.TSK_FS_TYPE_FAT_DETECT,
        pytsk3.TSK_FS_TYPE_FAT12,
        pytsk3.TSK_FS_TYPE_FAT16,
        pytsk3.TSK_FS_TYPE_FAT32,
    ]

    _TSK_HFS_FS_TYPES = [pytsk3.TSK_FS_TYPE_HFS, pytsk3.TSK_FS_TYPE_HFS_DETECT]

    _TSK_ISO9660_FS_TYPES = [
        pytsk3.TSK_FS_TYPE_ISO9660,
        pytsk3.TSK_FS_TYPE_ISO9660_DETECT,
    ]

    _TSK_NTFS_FS_TYPES = [pytsk3.TSK_FS_TYPE_NTFS, pytsk3.TSK_FS_TYPE_NTFS_DETECT]

    _TSK_UFS_FS_TYPES = [
        pytsk3.TSK_FS_TYPE_FFS_DETECT,
        pytsk3.TSK_FS_TYPE_FFS1,
        pytsk3.TSK_FS_TYPE_FFS1B,
        pytsk3.TSK_FS_TYPE_FFS2,
    ]

    _TSK_ATIME_FS_TYPES = [pytsk3.TSK_FS_TYPE_YAFFS2]
    _TSK_ATIME_FS_TYPES.extend(_TSK_EXT_FS_TYPES)
    _TSK_ATIME_FS_TYPES.extend(_TSK_FAT_FS_TYPES)
    _TSK_ATIME_FS_TYPES.extend(_TSK_HFS_FS_TYPES)
    _TSK_ATIME_FS_TYPES.extend(_TSK_NTFS_FS_TYPES)
    _TSK_ATIME_FS_TYPES.extend(_TSK_UFS_FS_TYPES)

    _TSK_BKUP_FS_TYPES = _TSK_HFS_FS_TYPES

    _TSK_CTIME_FS_TYPES = [pytsk3.TSK_FS_TYPE_YAFFS2]
    _TSK_CTIME_FS_TYPES.extend(_TSK_EXT_FS_TYPES)
    _TSK_CTIME_FS_TYPES.extend(_TSK_HFS_FS_TYPES)
    _TSK_CTIME_FS_TYPES.extend(_TSK_NTFS_FS_TYPES)
    _TSK_CTIME_FS_TYPES.extend(_TSK_UFS_FS_TYPES)

    _TSK_CRTIME_FS_TYPES = [pytsk3.TSK_FS_TYPE_EXT4]
    _TSK_CRTIME_FS_TYPES.extend(_TSK_FAT_FS_TYPES)
    _TSK_CRTIME_FS_TYPES.extend(_TSK_HFS_FS_TYPES)
    _TSK_CRTIME_FS_TYPES.extend(_TSK_ISO9660_FS_TYPES)
    _TSK_CRTIME_FS_TYPES.extend(_TSK_NTFS_FS_TYPES)

    _TSK_DTIME_FS_TYPES = _TSK_EXT_FS_TYPES

    _TSK_MTIME_FS_TYPES = [pytsk3.TSK_FS_TYPE_YAFFS2]
    _TSK_MTIME_FS_TYPES.extend(_TSK_EXT_FS_TYPES)
    _TSK_MTIME_FS_TYPES.extend(_TSK_FAT_FS_TYPES)
    _TSK_MTIME_FS_TYPES.extend(_TSK_HFS_FS_TYPES)
    _TSK_MTIME_FS_TYPES.extend(_TSK_NTFS_FS_TYPES)
    _TSK_MTIME_FS_TYPES.extend(_TSK_UFS_FS_TYPES)

    _TSK_HAS_NANO_FS_TYPES = frozenset(
        [
            pytsk3.TSK_FS_TYPE_EXFAT,
            pytsk3.TSK_FS_TYPE_EXT4,
            pytsk3.TSK_FS_TYPE_FFS2,
            pytsk3.TSK_FS_TYPE_HFS,
            pytsk3.TSK_FS_TYPE_NTFS,
        ]
    )

    _TSK_INTERNAL_ATTRIBUTE_TYPES = frozenset(
        [
            pytsk3.TSK_FS_ATTR_TYPE_APFS_COMP_REC,
            pytsk3.TSK_FS_ATTR_TYPE_APFS_DATA,
            pytsk3.TSK_FS_ATTR_TYPE_APFS_RSRC,
            pytsk3.TSK_FS_ATTR_TYPE_HFS_COMP_REC,
            pytsk3.TSK_FS_ATTR_TYPE_HFS_DATA,
            pytsk3.TSK_FS_ATTR_TYPE_HFS_RSRC,
            pytsk3.TSK_FS_ATTR_TYPE_UNIX_EXTENT,
            pytsk3.TSK_FS_ATTR_TYPE_UNIX_INDIR,
        ]
    )

    _ATTRIBUTE_TYPE_CLASS_MAPPINGS = {
        pytsk3.TSK_FS_ATTR_TYPE_HFS_EXT_ATTR: tsk_attribute.TSKExtendedAttribute,
        pytsk3.TSK_FS_ATTR_TYPE_NTFS_FNAME: tsk_attribute.TSKFileNameNTFSAttribute,
        pytsk3.TSK_FS_ATTR_TYPE_NTFS_OBJID: (
            tsk_attribute.TSKObjectIdentifierNTFSAttribute
        ),
        pytsk3.TSK_FS_ATTR_TYPE_NTFS_SEC: (
            tsk_attribute.TSKSecurityDescriptorNTFSAttribute
        ),
        pytsk3.TSK_FS_ATTR_TYPE_NTFS_SI: (
            tsk_attribute.TSKStandardInformationNTFSAttribute
        ),
    }

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        is_root=False,
        is_virtual=False,
        parent_inode=None,
        tsk_file=None,
    ):
        """Initializes a file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (TSKFileSystem): file system.
          path_spec (PathSpec): path specification.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
          is_virtual (Optional[bool]): True if the file entry is a virtual file
              entry emulated by the corresponding file system.
          parent_inode (Optional[int]): parent inode number.
          tsk_file (Optional[pytsk3.File]): TSK file.

        Raises:
          BackEndError: if the TSK File .info or .info.meta attribute is missing.
        """
        if (
            not tsk_file
            or not tsk_file.info
            or not tsk_file.info.meta
            or not tsk_file.info.fs_info
        ):
            tsk_file = file_system.GetTSKFileByPathSpec(path_spec)
        if (
            not tsk_file
            or not tsk_file.info
            or not tsk_file.info.meta
            or not tsk_file.info.fs_info
        ):
            raise errors.BackEndError(
                "Missing TSK File .info, .info.meta or .info.fs_info"
            )

        super().__init__(
            resolver_context,
            file_system,
            path_spec,
            is_root=is_root,
            is_virtual=is_virtual,
        )
        self._file_system_type = tsk_file.info.fs_info.ftype
        self._name = None
        self._parent_inode = parent_inode
        self._tsk_file = tsk_file

        # The type is an instance of pytsk3.TSK_FS_META_TYPE_ENUM.
        tsk_fs_meta_type = getattr(
            tsk_file.info.meta, "type", pytsk3.TSK_FS_META_TYPE_UNDEF
        )
        if tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_REG:
            self.entry_type = definitions.FILE_ENTRY_TYPE_FILE
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_DIR:
            self.entry_type = definitions.FILE_ENTRY_TYPE_DIRECTORY
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_LNK:
            self.entry_type = definitions.FILE_ENTRY_TYPE_LINK
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_CHR:
            self.entry_type = definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_BLK:
            self.entry_type = definitions.FILE_ENTRY_TYPE_BLOCK_DEVICE
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_FIFO:
            self.entry_type = definitions.FILE_ENTRY_TYPE_PIPE
        elif tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_SOCK:
            self.entry_type = definitions.FILE_ENTRY_TYPE_SOCKET

        # TODO: implement support for:
        # pytsk3.TSK_FS_META_TYPE_UNDEF
        # pytsk3.TSK_FS_META_TYPE_SHAD
        # pytsk3.TSK_FS_META_TYPE_WHT
        # pytsk3.TSK_FS_META_TYPE_VIRT

    def _GetAttributes(self):
        """Retrieves the attributes.

        Returns:
          list[TSKAttribute]: attributes.
        """
        if self._attributes is None:
            self._attributes = []

            for pytsk_attribute in self._tsk_file:
                if getattr(pytsk_attribute, "info", None):
                    attribute_type = getattr(pytsk_attribute.info, "type", None)
                    if attribute_type in self._TSK_INTERNAL_ATTRIBUTE_TYPES:
                        continue

                    # The data stream is returned as a name-less attribute of type
                    # pytsk3.TSK_FS_ATTR_TYPE_DEFAULT.
                    if (
                        attribute_type == pytsk3.TSK_FS_ATTR_TYPE_DEFAULT
                        and not getattr(pytsk_attribute.info, "name", None)
                    ):
                        continue

                    if self._file_system.IsExt():
                        attribute_class = tsk_attribute.TSKExtendedAttribute
                    else:
                        attribute_class = self._ATTRIBUTE_TYPE_CLASS_MAPPINGS.get(
                            attribute_type, tsk_attribute.TSKAttribute
                        )

                    attribute_object = attribute_class(self._tsk_file, pytsk_attribute)
                    self._attributes.append(attribute_object)

        return self._attributes

    def _GetDataStreams(self):
        """Retrieves the data streams.

        Returns:
          list[TSKDataStream]: data streams.
        """
        if self._data_streams is None:
            if self._file_system.IsHFS():
                known_data_attribute_types = (
                    pytsk3.TSK_FS_ATTR_TYPE_HFS_DEFAULT,
                    pytsk3.TSK_FS_ATTR_TYPE_HFS_DATA,
                    pytsk3.TSK_FS_ATTR_TYPE_HFS_RSRC,
                )
            elif self._file_system.IsNTFS():
                known_data_attribute_types = (pytsk3.TSK_FS_ATTR_TYPE_NTFS_DATA,)

            else:
                known_data_attribute_types = None

            self._data_streams = []

            tsk_fs_meta_type = getattr(
                self._tsk_file.info.meta, "type", pytsk3.TSK_FS_META_TYPE_UNDEF
            )
            if not known_data_attribute_types:
                if tsk_fs_meta_type == pytsk3.TSK_FS_META_TYPE_REG:
                    data_stream = tsk_data_stream.TSKDataStream(self, None)
                    self._data_streams.append(data_stream)

            else:
                for pytsk_attribute in self._tsk_file:
                    # NTFS allows directories to have data streams.
                    if (
                        not self._file_system.IsNTFS()
                        and tsk_fs_meta_type != pytsk3.TSK_FS_META_TYPE_REG
                    ):
                        continue

                    if getattr(pytsk_attribute, "info", None) is None:
                        continue

                    attribute_type = getattr(pytsk_attribute.info, "type", None)
                    if attribute_type in known_data_attribute_types:
                        data_stream = tsk_data_stream.TSKDataStream(
                            self, pytsk_attribute
                        )
                        self._data_streams.append(data_stream)

        return self._data_streams

    def _GetDirectory(self):
        """Retrieves a directory.

        Returns:
          TSKDirectory: a directory.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        inode = None
        tsk_file_info = getattr(self._tsk_file, "info", None)
        tsk_file_meta = getattr(tsk_file_info, "meta", None)
        if tsk_file_meta is not None:
            inode = getattr(tsk_file_meta, "addr", None)

        return tsk_directory.TSKDirectory(
            self._file_system, self.path_spec, inode=inode
        )

    def _GetLink(self):
        """Retrieves the link.

        Returns:
          str: path of the linked file.

        Raises:
          BackEndError: if the link is not formatted in UTF-8.
        """
        if self._link is None:
            self._link = ""

            # Note that the SleuthKit does not expose NTFS IO_REPARSE_TAG_MOUNT_POINT
            # or IO_REPARSE_TAG_SYMLINK as a link.
            link = getattr(self._tsk_file.info.meta, "link", None)
            if not link:
                return self._link

            try:
                # pytsk3 returns an UTF-8 encoded byte string.
                link = link.decode("utf8")
            except UnicodeError:
                raise errors.BackEndError("pytsk3 returned a non UTF-8 formatted link.")

            resolved_link = self._ResolveSymbolicLinkTarget(link)
            self._link = resolved_link or link

        return self._link

    def _GetStatAttribute(self):
        """Retrieves a stat attribute.

        Returns:
          StatAttribute: a stat attribute or None if not available.
        """
        mode = getattr(self._tsk_file.info.meta, "mode", None)
        if mode is not None:
            # We need to cast mode to an int since it is of type
            # pytsk3.TSK_FS_META_MODE_ENUM.
            mode = int(mode)

        stat_attribute = attribute.StatAttribute()
        stat_attribute.group_identifier = getattr(self._tsk_file.info.meta, "gid", None)
        stat_attribute.inode_number = getattr(self._tsk_file.info.meta, "addr", None)
        stat_attribute.mode = mode
        stat_attribute.number_of_links = getattr(
            self._tsk_file.info.meta, "nlink", None
        )
        stat_attribute.owner_identifier = getattr(self._tsk_file.info.meta, "uid", None)
        stat_attribute.size = getattr(self._tsk_file.info.meta, "size", None)
        stat_attribute.type = self.entry_type

        return stat_attribute

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          TSKFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            # Note that the inode of this directory is the parent inode of its
            # sub file entries, which allows them to open their parent by inode
            # instead of by location.
            parent_inode = getattr(self._tsk_file.info.meta, "addr", None)

            for path_spec, tsk_file in self._directory.GetEntriesWithTSKFile():
                yield TSKFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec,
                    parent_inode=parent_inode,
                    tsk_file=tsk_file,
                )

    def _GetTimeValue(self, name):
        """Retrieves a date and time value.

        Args:
          name (str): name of the date and time value, for example "atime" or
              "mtime".

        Returns:
          dfdatetime.DateTimeValues: date and time value or None if not available.
        """
        timestamp = getattr(self._tsk_file.info.meta, name, None)
        if timestamp is None:
            return None

        if self._file_system_type in self._TSK_HAS_NANO_FS_TYPES:
            fraction_of_second = getattr(
                self._tsk_file.info.meta, f"{name:s}_nano", None
            )
        else:
            fraction_of_second = None

        is_local_time = False
        precision = None

        if self._file_system_type in (pytsk3.TSK_FS_TYPE_EXT2, pytsk3.TSK_FS_TYPE_EXT3):
            precision = dfdatetime_definitions.PRECISION_1_SECOND

        elif self._file_system_type == pytsk3.TSK_FS_TYPE_EXT4:
            # Note that pytsk3 can return 0 for an ext4 creation time even if the inode
            # does not contain it.
            if name == "crtime" and timestamp == 0:
                return None

        elif self._file_system_type in (
            pytsk3.TSK_FS_TYPE_FAT12,
            pytsk3.TSK_FS_TYPE_FAT16,
            pytsk3.TSK_FS_TYPE_FAT32,
        ):
            is_local_time = True
            if name == "atime":
                precision = dfdatetime_definitions.PRECISION_1_DAY
            else:
                precision = dfdatetime_definitions.PRECISION_2_SECONDS

        elif self._file_system_type == pytsk3.TSK_FS_TYPE_NTFS:
            precision = dfdatetime_definitions.PRECISION_100_NANOSECONDS

        # Note that the SleuthKit does not support traditional HFS so no need to set
        # is_local_time HFS.

        date_time = tsk_time.TSKTime(
            fraction_of_second=fraction_of_second,
            precision=precision,
            timestamp=timestamp,
        )
        date_time.is_local_time = is_local_time
        return date_time

    @property
    def access_time(self):
        """dfdatetime.DateTimeValues: access time or None if not available."""
        if self._file_system_type not in self._TSK_ATIME_FS_TYPES:
            return None

        return self._GetTimeValue("atime")

    # TODO: add added time support, at least provided for APFS.

    @property
    def backup_time(self):
        """dfdatetime.DateTimeValues: backup time or None if not available."""
        if self._file_system_type not in self._TSK_BKUP_FS_TYPES:
            return None

        return self._GetTimeValue("bkup")

    @property
    def change_time(self):
        """dfdatetime.DateTimeValues: change time or None if not available."""
        if self._file_system_type not in self._TSK_CTIME_FS_TYPES:
            return None

        return self._GetTimeValue("ctime")

    @property
    def creation_time(self):
        """dfdatetime.DateTimeValues: creation time or None if not available."""
        if self._file_system_type not in self._TSK_CRTIME_FS_TYPES:
            return None

        return self._GetTimeValue("crtime")

    @property
    def deletion_time(self):
        """dfdatetime.DateTimeValues: deletion time or None if not available."""
        if self._file_system_type not in self._TSK_DTIME_FS_TYPES:
            return None

        return self._GetTimeValue("dtime")

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        if self._file_system_type not in self._TSK_MTIME_FS_TYPES:
            return None

        return self._GetTimeValue("mtime")

    # pylint: disable=missing-return-doc,missing-return-type-doc
    @property
    def name(self):
        """str: name of the file entry, which does not include the full path.

        Raises:
          BackEndError: if pytsk3 returns a non UTF-8 formatted name.
        """
        if self._name is None:
            if self._is_root:
                self._name = ""
                return self._name

            # If pytsk3.FS_Info.open() was used file.info has an attribute name
            # (pytsk3.TSK_FS_FILE) that contains the name string. Otherwise the
            # name from the path specification is used.
            name = None
            if getattr(self._tsk_file.info, "name", None) is not None:
                name = getattr(self._tsk_file.info.name, "name", None)

            if name is not None:
                try:
                    # pytsk3 returns an UTF-8 encoded byte string.
                    self._name = name.decode("utf8")
                except UnicodeError:
                    raise errors.BackEndError(
                        "pytsk3 returned a non UTF-8 formatted name."
                    )

            else:
                location = getattr(self.path_spec, "location", None)
                if location:
                    self._name = self._file_system.BasenamePath(location)

        return self._name

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        return getattr(self._tsk_file.info.meta, "size", None)

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents.

        Raises:
          BackEndError: if pytsk3 returns no file system block size or data stream
              size.
        """
        meta = getattr(self._tsk_file.info, "meta", None)
        meta_type = getattr(meta, "type", None)

        if self.entry_type == definitions.FILE_ENTRY_TYPE_DIRECTORY:
            allocated_extent_type = definitions.EXTENT_TYPE_DIRECTORY_ENTRIES
            attribute_types = (
                pytsk3.TSK_FS_ATTR_TYPE_DEFAULT,
                pytsk3.TSK_FS_ATTR_TYPE_NTFS_IDXALLOC,
            )
            allowed_names = (None, b"$I30")
        elif self.entry_type == definitions.FILE_ENTRY_TYPE_FILE:
            allocated_extent_type = definitions.EXTENT_TYPE_DATA
            attribute_types = (
                pytsk3.TSK_FS_ATTR_TYPE_DEFAULT,
                pytsk3.TSK_FS_ATTR_TYPE_HFS_DATA,
                pytsk3.TSK_FS_ATTR_TYPE_NTFS_DATA,
            )
            allowed_names = (None,)
        elif self.entry_type == definitions.FILE_ENTRY_TYPE_LINK:
            allocated_extent_type = definitions.EXTENT_TYPE_SYMBOLIC_LINK
            attribute_types = (
                pytsk3.TSK_FS_ATTR_TYPE_DEFAULT,
                pytsk3.TSK_FS_ATTR_TYPE_HFS_DATA,
                pytsk3.TSK_FS_ATTR_TYPE_NTFS_DATA,
            )
            allowed_names = (None,)
        elif self.entry_type is None and meta_type == pytsk3.TSK_FS_META_TYPE_VIRT:
            allocated_extent_type = definitions.EXTENT_TYPE_FILE_SYSTEM_METADATA
            attribute_types = (pytsk3.TSK_FS_ATTR_TYPE_DEFAULT,)
            allowed_names = (None,)
        else:
            return []

        data_attribute = None
        for pytsk_attribute in self._tsk_file:
            if not getattr(pytsk_attribute, "info", None):
                continue

            attribute_name = getattr(pytsk_attribute.info, "name", None)
            attribute_type = getattr(pytsk_attribute.info, "type", None)

            if attribute_name in allowed_names and attribute_type in attribute_types:
                data_attribute = pytsk_attribute
                break

        if not data_attribute:
            return []

        extents = tsk_data_stream.GetTSKAttributeExtents(
            self._file_system,
            data_attribute,
            allocated_extent_type=allocated_extent_type,
        )

        # pytsk3 represents inline fast symbolic links (for example on ext/UFS)
        # as a single sparse/filler run at offset 0.
        if (
            self.entry_type == definitions.FILE_ENTRY_TYPE_LINK
            and extents
            and all(
                entry_extent.extent_type == definitions.EXTENT_TYPE_SPARSE
                and entry_extent.offset == 0
                for entry_extent in extents
            )
        ):
            return []

        return extents

    def GetFileObject(self, data_stream_name=""):
        """Retrieves a file-like object of a specific data stream.

        Args:
          data_stream_name (Optional[str]): data stream name, where an empty
              string represents the default data stream.

        Returns:
          TSKFileIO: file-like object or None.
        """
        data_stream_names = [data_stream.name for data_stream in self._GetDataStreams()]

        if data_stream_name and data_stream_name not in data_stream_names:
            return None

        path_spec = self.path_spec
        if data_stream_name:
            # For HFS DECOMP fork name is exposed however libtsk 4.6.0 seems to handle
            # these differently when opened and the correct behavior seems to be
            # treating this as the default (nameless) fork instead. For context libtsk
            # 4.5.0 is unable to read the data steam and yields an error.
            if self._file_system.IsHFS() and data_stream_name == "DECOMP":
                if getattr(path_spec, "data_stream", None):
                    path_spec = copy.copy(path_spec)
                    setattr(path_spec, "data_stream", None)
            else:
                # Make sure to make the changes on a shallow copy of the path
                # specification, so we do not alter self.path_spec.
                path_spec = copy.copy(path_spec)
                setattr(path_spec, "data_stream", data_stream_name)
        elif getattr(path_spec, "data_stream", None):
            path_spec = copy.copy(path_spec)
            setattr(path_spec, "data_stream", None)

        return resolver.Resolver.OpenFileObject(
            path_spec, resolver_context=self._resolver_context
        )

    def GetLinkedFileEntry(self):
        """Retrieves the linked file entry, for example for a symbolic link.

        Returns:
          TSKFileEntry: linked file entry or None.
        """
        link = self._GetLink()
        if not link or not link.startswith(self._file_system.PATH_SEPARATOR):
            return None

        parent_path_spec = getattr(self.path_spec, "parent", None)
        path_spec = tsk_path_spec.TSKPathSpec(location=link, parent=parent_path_spec)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetParentFileEntry(self):
        """Retrieves the parent file entry.

        Returns:
          TSKFileEntry: parent file entry or None.
        """
        if self._is_root:
            return None

        location = getattr(self.path_spec, "location", None)
        parent_inode = self._parent_inode
        parent_location = (
            self._file_system.DirnamePath(location) if location is not None else None
        )
        if parent_inode is None and parent_location is None:
            return None

        if parent_location == "":
            parent_location = self._file_system.PATH_SEPARATOR

        root_inode = self._file_system.GetRootInode()
        if parent_inode is not None:
            is_root = root_inode is not None and parent_inode == root_inode
        else:
            is_root = parent_location == self._file_system.LOCATION_ROOT

        parent_path_spec = getattr(self.path_spec, "parent", None)
        path_spec = tsk_path_spec.TSKPathSpec(
            inode=parent_inode, location=parent_location, parent=parent_path_spec
        )
        try:
            tsk_file = self._file_system.GetTSKFileByPathSpec(path_spec)
        except (OSError, errors.PathSpecError):
            return None

        if tsk_file is None:
            return None

        return TSKFileEntry(
            self._resolver_context,
            self._file_system,
            path_spec,
            is_root=is_root,
            tsk_file=tsk_file,
        )

    def GetTSKFile(self):
        """Retrieves the SleuthKit file object.

        Returns:
          pytsk3.File: TSK file.

        Raises:
          PathSpecError: if the path specification is missing inode and location.
        """
        return self._tsk_file

    def IsAllocated(self):
        """Determines if the file entry is allocated.

        Returns:
          bool: True if the file entry is allocated.
        """
        # The flags are an instance of pytsk3.TSK_FS_META_FLAG_ENUM.
        flags = getattr(self._tsk_file.info.meta, "flags", 0)
        return bool(int(flags) & pytsk3.TSK_FS_META_FLAG_ALLOC)
