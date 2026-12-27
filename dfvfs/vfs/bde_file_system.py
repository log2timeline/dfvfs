"""The BDE file system implementation."""

import copy

import pybde

from dfvfs.lib import bde_helper
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import bde_path_spec
from dfvfs.resolver import resolver
from dfvfs.vfs import bde_file_entry
from dfvfs.vfs import root_only_file_system


class BDEFileSystem(root_only_file_system.RootOnlyFileSystem):
    """File system that uses pybde."""

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BDE

    _FILE_ENTRY_CLASS = bde_file_entry.BDEFileEntry

    def __init__(self, resolver_context, path_spec):
        """Initializes a file system.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._bde_volume = None
        self._file_object = None

    def _Close(self):
        """Closes the file system.

        Raises:
          OSError: if the close failed.
        """
        self._bde_volume.close()
        self._bde_volume = None
        self._file_object = None

    def _Open(self, mode="rb"):
        """Opens the file system defined by path specification.

        Args:
          mode (Optional[str]): file access mode. The default is 'rb'
              read-only binary.

        Raises:
          AccessError: if the access to open the file was denied.
          OSError: if the file system could not be opened.
          PathSpecError: if the path specification is incorrect.
          ValueError: if the path specification is invalid.
        """
        if not self._path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        bde_volume = pybde.volume()
        file_object = resolver.Resolver.OpenFileObject(
            self._path_spec.parent, resolver_context=self._resolver_context
        )

        bde_helper.BDEOpenVolume(
            bde_volume, self._path_spec, file_object, resolver.Resolver.key_chain
        )

        # Note that the resolver context caches file systems without the location,
        # hence a file system with a location that does not match cannot be opened.
        if not bde_helper.BDEVolumeMatchesPathSpec(bde_volume, self._path_spec):
            bde_volume.close()
            raise errors.PathSpecError(
                "Path specification location does not match BDE volume."
            )

        self._bde_volume = bde_volume
        self._file_object = file_object

    def FileEntryExistsByPathSpec(self, path_spec):
        """Determines if a file entry for a path specification exists.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          bool: True if the file entry exists.
        """
        if (
            path_spec is None
            or getattr(path_spec, "type_indicator", None) != self.type_indicator
            or not bde_helper.BDEVolumeMatchesPathSpec(self._bde_volume, path_spec)
        ):
            return False

        # The location can be an alias of that of the file system, such as "/bde1"
        # and "/bde{GUID}", and was already compared with the BDE volume.
        path_spec = copy.copy(path_spec)
        path_spec.location = self._path_spec.location

        return super().FileEntryExistsByPathSpec(path_spec)

    def GetBDEVolume(self):
        """Retrieves the BDE volume.

        Returns:
          pybde.volume: BDE volume.
        """
        return self._bde_volume

    def GetRootFileEntry(self):
        """Retrieves the root file entry.

        Returns:
          BDEFileEntry: file entry or None.
        """
        path_spec = bde_path_spec.BDEPathSpec(
            location=self._path_spec.location,
            parent=self._path_spec.parent,
            password=getattr(self._path_spec, "password", None),
            recovery_password=getattr(self._path_spec, "recovery_password", None),
            startup_key=getattr(self._path_spec, "startup_key", None),
        )
        return self.GetFileEntryByPathSpec(path_spec)
