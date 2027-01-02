"""The Overlay file entry implementation."""

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.resolver import resolver
from dfvfs.vfs import file_entry
from dfvfs.vfs import overlay_directory


class OverlayFileEntry(file_entry.FileEntry):
    """File system file entry for Overlay."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OVERLAY

    def __init__(
        self,
        resolver_context,
        file_system,
        path_spec,
        base_file_entry=None,
        layer_entries=None,
        is_root=False,
        is_virtual=False,
    ):
        """Initializes an Overlay file entry.

        Args:
          resolver_context (Context): resolver context.
          file_system (OverlayFileSystem): file system.
          path_spec (OverlayPathSpec): path specification.
          base_file_entry (Optional[FileEntry]): winning backing layer file
              entry.
          layer_entries (Optional[list[FileEntry]]): active backing layer
              directory entries ordered from top to bottom.
          is_root (Optional[bool]): True if the file entry is the root file entry
              of the corresponding file system.
          is_virtual (Optional[bool]): True if the file entry is a virtual file
              entry emulated by the corresponding file system.

        Raises:
          BackEndError: if the backing file entry cannot be resolved.
        """
        location = getattr(path_spec, "location", None)
        if base_file_entry is None:
            base_file_entry, resolved_layer_entries = file_system.ResolveOverlayPath(
                location
            )
            if layer_entries is None and resolved_layer_entries:
                layer_entries = resolved_layer_entries

        if base_file_entry is None:
            raise errors.BackEndError("Missing backing overlay file entry.")

        super().__init__(
            resolver_context,
            file_system,
            path_spec,
            is_root=is_root,
            is_virtual=is_virtual,
        )
        self._base_file_entry = base_file_entry
        self._layer_entries = layer_entries

        if is_root:
            self._name = ""
        else:
            normalized_location = file_system.NormalizeLocation(location)
            self._name = (
                file_system.BasenamePath(normalized_location)
                if normalized_location
                else ""
            )

        self.entry_type = base_file_entry.entry_type

    def _GetAttributes(self):
        """Retrieves the attributes.

        Returns:
          list[Attribute]: attributes.
        """
        if self._attributes is None:
            self._attributes = list(self._base_file_entry.attributes)
        return self._attributes

    def _GetDataStreams(self):
        """Retrieves the data streams.

        Returns:
          list[DataStream]: data streams.
        """
        if self._data_streams is None:
            self._data_streams = list(self._base_file_entry.data_streams)
        return self._data_streams

    def _GetDirectory(self):
        """Retrieves the directory.

        Returns:
          OverlayDirectory: directory or None if not available.
        """
        if self.entry_type != definitions.FILE_ENTRY_TYPE_DIRECTORY:
            return None

        return overlay_directory.OverlayDirectory(
            self._file_system, self.path_spec, layer_entries=self._layer_entries
        )

    def _GetLink(self):
        """Retrieves the link.

        Returns:
          str: path of the linked file.
        """
        if self._link is None:
            self._link = self._base_file_entry.link or ""
        return self._link

    def _GetStatAttribute(self):
        """Retrieves a stat attribute.

        Returns:
          StatAttribute: a stat attribute or None if not available.
        """
        return self._base_file_entry.GetStatAttribute()

    def _GetSubFileEntries(self):
        """Retrieves sub file entries.

        Yields:
          OverlayFileEntry: a sub file entry.
        """
        if self._directory is None:
            self._directory = self._GetDirectory()

        if self._directory:
            for (
                path_spec,
                sub_base_file_entry,
            ) in self._directory.GetEntriesWithFileEntries():
                yield OverlayFileEntry(
                    self._resolver_context,
                    self._file_system,
                    path_spec,
                    base_file_entry=sub_base_file_entry,
                )

    @property
    def access_time(self):
        """dfdatetime.DateTimeValues: access time or None if not available."""
        return self._base_file_entry.access_time

    @property
    def added_time(self):
        """dfdatetime.DateTimeValues: added time or None if not available."""
        return self._base_file_entry.added_time

    @property
    def backup_time(self):
        """dfdatetime.DateTimeValues: backup time or None if not available."""
        return self._base_file_entry.backup_time

    @property
    def change_time(self):
        """dfdatetime.DateTimeValues: change time or None if not available."""
        return self._base_file_entry.change_time

    @property
    def creation_time(self):
        """dfdatetime.DateTimeValues: creation time or None if not available."""
        return self._base_file_entry.creation_time

    @property
    def deletion_time(self):
        """dfdatetime.DateTimeValues: deletion time or None if not available."""
        return self._base_file_entry.deletion_time

    @property
    def modification_time(self):
        """dfdatetime.DateTimeValues: modification time or None if not available."""
        return self._base_file_entry.modification_time

    @property
    def name(self):
        """str: name of the file entry, which does not include the full path."""
        return self._name

    @property
    def name_aliases(self):
        """List[str]: name aliases of the file entry."""
        return self._base_file_entry.name_aliases

    @property
    def size(self):
        """int: size of the file entry in bytes or None if not available."""
        return self._base_file_entry.size

    def GetBaseFileEntry(self):
        """Retrieves the winning backing layer file entry.

        Returns:
          FileEntry: backing layer file entry.
        """
        return self._base_file_entry

    def GetExtents(self):
        """Retrieves the extents.

        Returns:
          list[Extent]: the extents.
        """
        return self._base_file_entry.GetExtents()

    def GetFileObject(self, data_stream_name=""):
        """Retrieves a file-like object of a specific data stream.

        Args:
          data_stream_name (Optional[str]): name of the data stream, where an empty
              string represents the default data stream.

        Returns:
          FileIO: a file-like object or None if not available.
        """
        if data_stream_name:
            return self._base_file_entry.GetFileObject(
                data_stream_name=data_stream_name
            )

        return resolver.Resolver.OpenFileObject(
            self.path_spec, resolver_context=self._resolver_context
        )

    def GetLinkedFileEntry(self):
        """Retrieves the linked file entry, for example for a symbolic link.

        Returns:
          OverlayFileEntry: linked file entry or None if not available.
        """
        if not self.IsLink():
            return None

        link = self._GetLink()
        if not link:
            return None

        resolved_link = self._ResolveSymbolicLinkTarget(link)
        if not resolved_link:
            return None

        path_spec = self._file_system.NewOverlayPathSpec(resolved_link)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def GetParentFileEntry(self):
        """Retrieves the parent file entry.

        Returns:
          OverlayFileEntry: parent file entry or None if not available.
        """
        if self._is_root:
            return None

        location = getattr(self.path_spec, "location", None)
        normalized_location = self._file_system.NormalizeLocation(location)
        if normalized_location is None:
            return None

        parent_location = self._file_system.DirnamePath(normalized_location)
        if parent_location is None:
            return None
        if parent_location == "":
            parent_location = self._file_system.LOCATION_ROOT

        path_spec = self._file_system.NewOverlayPathSpec(parent_location)
        return self._file_system.GetFileEntryByPathSpec(path_spec)

    def HasExternalData(self):
        """Determines if the file entry has external stored data.

        Returns:
          bool: True if the file entry has external stored data.
        """
        return self._base_file_entry.HasExternalData()

    def IsAllocated(self):
        """Determines if the file entry is allocated.

        Returns:
          bool: True if the file entry is allocated.
        """
        return self._base_file_entry.IsAllocated()
