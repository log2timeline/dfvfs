"""The resolver context object."""

import hashlib
import weakref

from dfvfs.credentials import manager as credentials_manager
from dfvfs.lib import definitions
from dfvfs.mount import manager as mount_manager
from dfvfs.path import keramics_path_spec


class Context:
    """Resolver context."""

    _DEFAULT_KEY_CHAIN = None

    _FILE_SYSTEM_CACHE_ATTRIBUTES = {
        definitions.TYPE_INDICATOR_BDE: ("location",),
        definitions.TYPE_INDICATOR_COMPRESSED_STREAM: ("compression_method",),
        definitions.TYPE_INDICATOR_DATA_RANGE: ("range_offset", "range_size"),
        definitions.TYPE_INDICATOR_ENCODED_STREAM: ("encoding_method",),
        definitions.TYPE_INDICATOR_ENCRYPTED_STREAM: (
            "encryption_method",
            "cipher_mode",
        ),
        definitions.TYPE_INDICATOR_SQLITE_BLOB: ("table_name", "column_name"),
        definitions.TYPE_INDICATOR_TSK_PARTITION: ("sector_size",),
    }

    def __init__(self):
        """Initializes the resolver context."""
        super().__init__()
        # The WeakValueDictionary will maintain a (weak) reference to a VFS object
        # as long as the object is (strong) referenced by other objects. If an
        # object has no remaining (strong) references it is removed from the
        # WeakValueDictionary.
        self._file_object_cache = weakref.WeakValueDictionary()
        self._file_system_cache = weakref.WeakValueDictionary()
        self._mount_points = {}

    def _ContainsMount(self, root_value, mount_comparable):
        """Determines if a cached key references a mount point.

        Args:
          root_value (object): cached key value.
          mount_comparable (str): comparable representation of the mount point.

        Returns:
          bool: True if the cached key references the mount point.
        """
        stack = [root_value]
        while stack:
            value = stack.pop()
            if isinstance(value, tuple):
                if (
                    len(value) in (2, 3)
                    and value[0] == definitions.TYPE_INDICATOR_MOUNT
                    and value[1] == mount_comparable
                ):
                    return True
                stack.extend(value)
        return False

    def _GetCredentialAttributeNames(self, path_spec):
        """Retrieves sorted credential attribute names for a path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          tuple[str, ...]: credential attribute names, or empty tuple.
        """
        credentials = credentials_manager.CredentialsManager.GetCredentials(path_spec)
        if not credentials:
            return ()

        return tuple(sorted(credentials.CREDENTIALS))

    def _GetCredentialDigest(self, path_spec):
        """Computes a non-secret digest of path specification and keychain credentials.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          tuple: hashed representations of credentials (or None when unset).
        """
        attribute_names = self._GetCredentialAttributeNames(path_spec)
        digest_parts = []
        for attribute_name in attribute_names:
            value = getattr(path_spec, attribute_name, None) or None
            if not value and self._DEFAULT_KEY_CHAIN is not None:
                value = self._DEFAULT_KEY_CHAIN.GetCredential(path_spec, attribute_name)
            if value is None:
                digest_parts.append(None)
            elif isinstance(value, (bytes, bytearray)):
                digest_parts.append(("bytes", hashlib.sha256(value).digest()))
            elif isinstance(value, str):
                digest_parts.append(
                    ("str", hashlib.sha256(value.encode("utf-8")).digest())
                )
            else:
                digest_parts.append(
                    (
                        type(value).__name__,
                        hashlib.sha256(repr(value).encode("utf-8")).digest(),
                    )
                )

        return tuple(digest_parts)

    def _GetFileObjectCacheIdentifier(self, path_spec, visited_mount_points=None):
        """Determines the file object cache identifier for the path specification.

        Args:
          path_spec (PathSpec): path specification.
          visited_mount_points (Optional[set[str]]): mount point identifiers
              already visited while resolving mount chains.

        Returns:
          object: collision-resistant identifier of the file object.
        """
        if visited_mount_points is None:
            visited_mount_points = set()

        chain = []
        visited_nodes = set()
        current = path_spec
        base_identifier = None

        while current is not None:
            if current.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
                mount_point = getattr(current, "identifier", None)
                if mount_point and mount_point not in visited_mount_points:
                    mounted_path_spec = self.GetMountPoint(mount_point)
                    if mounted_path_spec is not None:
                        visited_mount_points.add(mount_point)
                        current = mounted_path_spec
                        continue

            node_identifier = id(current)
            if node_identifier in visited_nodes:
                raise ValueError("Circular path specification parent reference.")
            visited_nodes.add(node_identifier)

            get_own_comparable_key = getattr(current, "GetOwnComparableKey", None)
            if get_own_comparable_key is not None:
                chain.append((current, get_own_comparable_key))
                current = current.parent
                continue

            get_comparable_tuple = getattr(current, "GetComparableTuple", None)
            if get_comparable_tuple is not None:
                base_identifier = get_comparable_tuple()
            else:
                base_identifier = current.comparable
            break

        entries = []
        if base_identifier is not None:
            entries.append(("__base__", base_identifier))
        for node, get_own_comparable_key in reversed(chain):
            if node.type_indicator == definitions.TYPE_INDICATOR_OVERLAY:
                overlay_key = (
                    getattr(node, "location", None),
                    self._GetOverlayLayersKey(
                        node, visited_mount_points=visited_mount_points
                    ),
                )
                entries.append((node.type_indicator, overlay_key))
                continue

            type_indicator, own_key = get_own_comparable_key()
            if self._GetCredentialAttributeNames(node):
                credential_digest = self._GetCredentialDigest(node)
                entries.append((type_indicator, own_key, credential_digest))
            else:
                entries.append((type_indicator, own_key))

        return tuple(entries)

    def _GetFileSystemCacheIdentifier(self, path_spec):
        """Determines the file system cache identifier for the path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          tuple: collision-resistant identifier of the VFS object.
        """
        parent_identifier = None
        if path_spec.parent is not None:
            parent_identifier = self._GetFileObjectCacheIdentifier(path_spec.parent)

        if path_spec.type_indicator == definitions.TYPE_INDICATOR_KERAMICS:
            extra_values = (self._GetKeramicsRootKey(path_spec),)
        elif path_spec.type_indicator == definitions.TYPE_INDICATOR_OVERLAY:
            extra_values = self._GetOverlayLayersKey(path_spec)
        else:
            extra_attribute_names = self._FILE_SYSTEM_CACHE_ATTRIBUTES.get(
                path_spec.type_indicator, ()
            )
            extra_values = tuple(
                (
                    getattr(path_spec, attribute_name, None) or None
                    if attribute_name == "cipher_mode"
                    else getattr(path_spec, attribute_name, None)
                )
                for attribute_name in extra_attribute_names
            )
            if self._GetCredentialAttributeNames(path_spec):
                extra_values += (self._GetCredentialDigest(path_spec),)

        return (parent_identifier, path_spec.type_indicator, extra_values)

    def _GetOverlayLayersKey(self, path_spec, visited_mount_points=None):
        """Determines a cache key identifying the layers of an overlay path spec.

        Args:
          path_spec (PathSpec): overlay path specification.
          visited_mount_points (Optional[set[str]]): mount point identifiers
              already visited while resolving mount chains.

        Returns:
          tuple: hashable identifier for the overlay upper and lower layers.
        """
        base_visited = set(visited_mount_points) if visited_mount_points else set()
        upper_path_spec = getattr(path_spec, "upper_path_spec", None)
        lower_path_specs = getattr(path_spec, "lower_path_specs", None) or ()

        upper_key = (
            self._GetFileObjectCacheIdentifier(
                upper_path_spec, visited_mount_points=set(base_visited)
            )
            if upper_path_spec is not None
            else None
        )
        lower_keys = tuple(
            self._GetFileObjectCacheIdentifier(
                layer_path_spec, visited_mount_points=set(base_visited)
            )
            for layer_path_spec in lower_path_specs
        )
        return (upper_key, lower_keys)

    def _GetKeramicsRootKey(self, path_spec):
        """Determines a cache key identifying the Keramics file system root.

        Args:
          path_spec (PathSpec): Keramics path specification.

        Returns:
          object: hashable identifier for the Keramics file system root.
        """
        pykeramics_location = getattr(path_spec, "location", None)
        if pykeramics_location is None:
            return None

        return keramics_path_spec.KeramicsPathSpec.GetRootLocationString(
            pykeramics_location
        )

    def _InvalidateMountPointCache(self, mount_point):
        """Removes cached entries that reference an unresolved mount point.

        Args:
          mount_point (str): mount point identifier.
        """
        mount_comparable = (
            f"type: {definitions.TYPE_INDICATOR_MOUNT:s}, "
            f"identifier: {mount_point:s}\n"
        )

        for cache in (self._file_object_cache, self._file_system_cache):
            stale_keys = [
                key
                for key in list(cache.keys())
                if self._ContainsMount(key, mount_comparable)
            ]
            for key in stale_keys:
                cache.pop(key, None)

    def CacheFileObject(self, path_spec, file_object):
        """Caches a file-like object based on a path specification.

        Args:
          path_spec (PathSpec): path specification.
          file_object (FileIO): file-like object.

        Raises:
          KeyError: if the file object already is cached.
        """
        identifier = self._GetFileObjectCacheIdentifier(path_spec)

        if identifier in self._file_object_cache:
            raise KeyError(
                f"File object already cached for identifier: {path_spec.comparable:s}"
            )

        self._file_object_cache[identifier] = file_object

    def CacheFileSystem(self, path_spec, file_system):
        """Caches a file system object based on a path specification.

        Args:
          path_spec (PathSpec): path specification.
          file_system (FileSystem): file system object.

        Raises:
          KeyError: if the file system already is cached.
        """
        identifier = self._GetFileSystemCacheIdentifier(path_spec)

        if identifier in self._file_system_cache:
            raise KeyError(f"File system already cached for identifier: {identifier!s}")

        self._file_system_cache[identifier] = file_system

    def DeregisterMountPoint(self, mount_point):
        """Deregisters a path specification mount point.

        Args:
          mount_point (str): mount point identifier.

        Raises:
          KeyError: if the corresponding mount point is not set.
        """
        if mount_point not in self._mount_points:
            raise KeyError(f"Mount point: {mount_point:s} not set.")

        del self._mount_points[mount_point]
        self._InvalidateMountPointCache(mount_point)

    def Empty(self):
        """Empties the caches."""
        self._file_object_cache.clear()
        self._file_system_cache.clear()

    def GetFileObject(self, path_spec):
        """Retrieves a file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileIO: a file-like object or None if not cached.
        """
        identifier = self._GetFileObjectCacheIdentifier(path_spec)
        return self._file_object_cache.get(identifier)

    def GetFileSystem(self, path_spec):
        """Retrieves a file system object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          FileSystem: a file system object or None if not cached.
        """
        identifier = self._GetFileSystemCacheIdentifier(path_spec)
        return self._file_system_cache.get(identifier)

    def GetMountPoint(self, mount_point):
        """Retrieves the path specification of a mount point.

        Args:
          mount_point (str): mount point identifier.

        Returns:
          PathSpec: path specification of the mount point or None if the mount
              point does not exists.
        """
        path_spec = self._mount_points.get(mount_point)
        if not path_spec:
            path_spec = mount_manager.MountPointManager.GetMountPoint(mount_point)
        return path_spec

    def RegisterMountPoint(self, mount_point, path_spec):
        """Registers a path specification mount point.

        Args:
          mount_point (str): mount point identifier.
          path_spec (PathSpec): path specification of the mount point.

        Raises:
          KeyError: if the corresponding mount point is already set.
        """
        if mount_point in self._mount_points:
            raise KeyError(f"Mount point: {mount_point:s} already set.")

        self._mount_points[mount_point] = path_spec
        self._InvalidateMountPointCache(mount_point)

    @classmethod
    def SetDefaultKeyChain(cls, key_chain):
        """Sets the default key chain used when computing credential digests.

        Args:
          key_chain (KeyChain): key chain instance.
        """
        cls._DEFAULT_KEY_CHAIN = key_chain
