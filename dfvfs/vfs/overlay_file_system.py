"""The Overlay file system implementation."""

import os

from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import overlay_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import file_system
from dfvfs.vfs import overlay_file_entry


class OverlayFileSystem(file_system.FileSystem):
    """Overlay file system."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_OVERLAY

    _OPAQUE_XATTR_NAMES = frozenset(["trusted.overlay.opaque", "user.overlay.opaque"])

    def __init__(self, resolver_context, path_spec):
        """Initializes an Overlay file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (OverlayPathSpec): path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._layer_file_systems = []
        self._layer_root_entries = []
        self._lower_path_specs = ()
        self._upper_path_spec = None

    def _Close(self):
        """Closes the Overlay file system."""
        self._layer_file_systems = []
        self._layer_root_entries = []

    def _NormalizePathSegments(self, location):
        """Normalizes an overlay location into safe path segments.

        Args:
          location (str): overlay location starting with '/'.

        Returns:
          list[str]: normalized path segments, or None if invalid or escaping
              root.
        """
        if (
            not self._IsValidLocation(location)
            or not location
            or not location.startswith(self.LOCATION_ROOT)
        ):
            return None

        normalized_segments = []
        for segment in location.split(self.PATH_SEPARATOR):
            if not segment or segment == ".":
                continue
            if segment == "..":
                if not normalized_segments:
                    return None
                normalized_segments.pop()
                continue
            normalized_segments.append(segment)

        return normalized_segments

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb' which
              represents read-only binary.

        Raises:
          BackEndError: if any overlay layer cannot be opened or is not a
              directory.
          PathSpecError: if the path specification has missing or duplicate
              overlay layers.
        """
        upper_path_spec = getattr(self._path_spec, "upper_path_spec", None)
        lower_path_specs = tuple(
            getattr(self._path_spec, "lower_path_specs", None) or ()
        )

        combined_layers = (
            (upper_path_spec,) if upper_path_spec is not None else ()
        ) + lower_path_specs
        if not combined_layers:
            raise errors.PathSpecError(
                "Overlay path specification missing lower and upper layers."
            )

        if len(set(combined_layers)) != len(combined_layers):
            raise errors.PathSpecError(
                "Lower and upper path specifications are not unique."
            )

        layer_file_systems = []
        layer_root_entries = []
        for index, layer_path_spec in enumerate(combined_layers):
            layer_file_system = resolver.Resolver.OpenFileSystem(
                layer_path_spec, resolver_context=self._resolver_context
            )
            if not layer_file_system:
                raise errors.BackEndError(
                    f"Unable to open the file system at layer {index:d}."
                )

            layer_root_entry = layer_file_system.GetFileEntryByPathSpec(layer_path_spec)
            if layer_root_entry is None:
                raise errors.BackEndError(
                    f"Unable to open root directory at layer {index:d}."
                )

            if not layer_root_entry.IsDirectory():
                raise errors.BackEndError(
                    f"Layer {index:d} path specification is not a directory."
                )

            layer_file_systems.append(layer_file_system)
            layer_root_entries.append(layer_root_entry)

        self._layer_file_systems = layer_file_systems
        self._layer_root_entries = layer_root_entries
        self._lower_path_specs = lower_path_specs
        self._upper_path_spec = upper_path_spec

    @property
    def lower_path_specs(self):
        """Tuple[PathSpec, ...]: ordered lower layer path specifications."""
        return self._lower_path_specs

    @property
    def upper_path_spec(self):
        """PathSpec: optional upper layer path specification."""
        return self._upper_path_spec

    @classmethod
    def IsOpaqueDirectory(cls, file_entry):
        """Determines if a directory file entry is marked opaque in OverlayFS.

        Args:
          file_entry (FileEntry): backing layer file entry.

        Returns:
          bool: True if the directory has an opaque overlay extended attribute.
        """
        if not file_entry or not file_entry.IsDirectory():
            return False

        for attribute_object in file_entry.attributes:
            attribute_name = getattr(attribute_object, "name", None)
            if attribute_name not in cls._OPAQUE_XATTR_NAMES:
                continue

            if hasattr(attribute_object, "seek"):
                attribute_object.seek(0, os.SEEK_SET)
            if attribute_object.read() == b"y":
                return True

        return False

    @classmethod
    def IsWhiteout(cls, file_entry):
        """Determines if a backing layer file entry represents an OverlayFS whiteout.

        Args:
          file_entry (FileEntry): backing layer file entry.

        Returns:
          bool: True if the file entry is a whiteout entry.
        """
        if not file_entry:
            return False

        if file_entry.entry_type == definitions.FILE_ENTRY_TYPE_WHITEOUT:
            return True

        if file_entry.entry_type == definitions.FILE_ENTRY_TYPE_CHARACTER_DEVICE:
            stat_attribute = file_entry.GetStatAttribute()
            if stat_attribute and stat_attribute.device_number in (0, (0, 0)):
                return True

        return False

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.
        """
        location = getattr(path_spec, "location", None)
        base_file_entry, _ = self.ResolveOverlayPath(location)
        return base_file_entry is not None

    def GetFileEntryByPathSpec(self, path_spec):
        """Retrieves a file entry for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          OverlayFileEntry: file entry or None if not available.
        """
        location = getattr(path_spec, "location", None)
        normalized_location = self.NormalizeLocation(location)
        if normalized_location is None:
            return None

        base_file_entry, active_layer_entries = self.ResolveOverlayPath(location)
        if base_file_entry is None:
            return None

        is_root = normalized_location == self.LOCATION_ROOT
        return overlay_file_entry.OverlayFileEntry(
            self._resolver_context,
            self,
            path_spec,
            base_file_entry=base_file_entry,
            layer_entries=active_layer_entries or None,
            is_root=is_root,
        )

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          OverlayFileEntry: root file entry or None if not available.
        """
        path_spec = self.NewOverlayPathSpec(self.LOCATION_ROOT)
        return self.GetFileEntryByPathSpec(path_spec)

    def NewOverlayPathSpec(self, location):
        """Creates an OverlayPathSpec bound to this file system's layers.

        Args:
          location (str): overlay location.

        Returns:
          OverlayPathSpec: path specification.
        """
        return overlay_path_spec.OverlayPathSpec(
            location=location,
            lower_path_specs=self._lower_path_specs,
            upper_path_spec=self._upper_path_spec,
        )

    def NormalizeLocation(self, location):
        """Normalizes an overlay location string.

        Args:
          location (str): overlay location starting with '/'.

        Returns:
          str: normalized location starting with '/', or None if invalid.
        """
        segments = self._NormalizePathSegments(location)
        if segments is None:
            return None

        if not segments:
            return self.LOCATION_ROOT

        return self.JoinPath(segments)

    def ResolveOverlayPath(self, location):
        """Resolves an overlay location across layers from top to bottom.

        Args:
          location (str): overlay location starting with '/'.

        Returns:
          tuple[FileEntry, list[FileEntry]]: winning backing layer file entry
              (or None if missing/whited out) and active backing layer directory
              entries when the resolved entry is a directory.
        """
        # shortcut: trusted.overlay.redirect and trusted.overlay.metacopy xattrs
        # are not resolved, add when redirect_dir or metacopy containers are needed.
        segments = self._NormalizePathSegments(location)
        if segments is None or not self._layer_root_entries:
            return None, []

        active_entries = []
        for root_entry in self._layer_root_entries:
            active_entries.append(root_entry)
            if self.IsOpaqueDirectory(root_entry):
                break

        if not segments:
            return active_entries[0], active_entries

        has_trailing_separator = location != self.LOCATION_ROOT and location.endswith(
            self.PATH_SEPARATOR
        )

        last_segment_index = len(segments) - 1
        first_entry = None
        for segment_index, segment in enumerate(segments):
            first_entry = None
            next_entries = []

            for directory_entry in active_entries:
                child_entry = directory_entry.GetSubFileEntryByName(segment)
                if child_entry is None:
                    continue

                if self.IsWhiteout(child_entry):
                    break

                if first_entry is None:
                    first_entry = child_entry
                    if not child_entry.IsDirectory():
                        break
                    next_entries.append(child_entry)
                    if self.IsOpaqueDirectory(child_entry):
                        break
                else:
                    if not child_entry.IsDirectory():
                        break
                    next_entries.append(child_entry)
                    if self.IsOpaqueDirectory(child_entry):
                        break

            if first_entry is None:
                return None, []

            if not first_entry.IsDirectory():
                if segment_index < last_segment_index or has_trailing_separator:
                    return None, []
                return first_entry, []

            active_entries = next_entries

        return first_entry, active_entries
