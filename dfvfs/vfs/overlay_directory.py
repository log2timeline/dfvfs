"""The Overlay directory implementation."""

from dfvfs.vfs import directory


class OverlayDirectory(directory.Directory):
    """Overlay file system directory."""

    def __init__(self, file_system, path_spec, layer_entries=None):
        """Initializes an Overlay directory.

        Args:
          file_system (OverlayFileSystem): file system.
          path_spec (OverlayPathSpec): path specification.
          layer_entries (Optional[list[FileEntry]]): active backing layer
              directory entries ordered from top to bottom.
        """
        super().__init__(file_system, path_spec)
        self._layer_entries = layer_entries

    def _EntriesGenerator(self):
        """Retrieves directory entries.

        Since a directory can contain a vast number of entries using
        a generator is more memory efficient.

        Yields:
          OverlayPathSpec: path specification.
        """
        for path_spec, _ in self.GetEntriesWithFileEntries():
            yield path_spec

    def GetEntriesWithFileEntries(self):
        """Retrieves directory entries paired with their winning base entries.

        Yields:
          tuple[OverlayPathSpec, FileEntry]: overlay path specification and
              winning backing layer file entry.
        """
        location = getattr(self.path_spec, "location", None)
        normalized_location = self._file_system.NormalizeLocation(location)
        if normalized_location is None:
            return

        layer_entries = self._layer_entries
        if layer_entries is None:
            base_file_entry, layer_entries = self._file_system.ResolveOverlayPath(
                location
            )
            if base_file_entry is None or not layer_entries:
                return

        seen_names = set()
        whiteout_names = set()

        for layer_directory_entry in layer_entries:
            for sub_file_entry in layer_directory_entry.sub_file_entries:
                entry_name = sub_file_entry.name
                if (
                    not entry_name
                    or entry_name in seen_names
                    or entry_name in whiteout_names
                ):
                    continue

                if self._file_system.IsWhiteout(sub_file_entry):
                    whiteout_names.add(entry_name)
                    continue

                seen_names.add(entry_name)
                entry_location = self._file_system.JoinPath(
                    [normalized_location, entry_name]
                )
                child_path_spec = self._file_system.NewOverlayPathSpec(entry_location)
                yield child_path_spec, sub_file_entry
