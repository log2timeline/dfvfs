"""The resolver context object."""

import hashlib
import weakref

from dfvfs.lib import definitions
from dfvfs.mount import manager as mount_manager


class Context:
    """Resolver context."""

    _FILE_SYSTEM_CACHE_ATTRIBUTES = {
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

    _CREDENTIAL_ATTRIBUTES_BY_TYPE = {
        definitions.TYPE_INDICATOR_APFS_CONTAINER: (
            "password",
            "recovery_password",
        ),
        definitions.TYPE_INDICATOR_BDE: (
            "password",
            "recovery_password",
            "startup_key",
        ),
        definitions.TYPE_INDICATOR_CS: (
            "encrypted_root_plist",
            "password",
            "recovery_password",
        ),
        definitions.TYPE_INDICATOR_ENCRYPTED_STREAM: (
            "cipher_mode",
            "initialization_vector",
            "key",
        ),
        definitions.TYPE_INDICATOR_LUKSDE: ("password",),
    }

    _DEFAULT_KEY_CHAIN = None

    @classmethod
    def SetDefaultKeyChain(cls, key_chain):
        """Sets the default key chain used when computing credential digests.

        Args:
          key_chain (KeyChain): key chain instance.
        """
        cls._DEFAULT_KEY_CHAIN = key_chain

    def _GetCredentialDigest(self, path_spec):
        """Computes a non-secret digest of path specification and keychain credentials.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          tuple: hashed representations of credentials (or None when unset).
        """
        attribute_names = self._CREDENTIAL_ATTRIBUTES_BY_TYPE.get(
            path_spec.type_indicator, ()
        )
        digest_parts = []
        for attribute_name in attribute_names:
            value = getattr(path_spec, attribute_name, None)
            if not value and self._DEFAULT_KEY_CHAIN is not None:
                value = self._DEFAULT_KEY_CHAIN.GetCredential(path_spec, attribute_name)
            if value is None:
                digest_parts.append(None)
            elif isinstance(value, (bytes, bytearray)):
                digest_parts.append(hashlib.sha256(value).digest())
            elif isinstance(value, str):
                digest_parts.append(hashlib.sha256(value.encode("utf-8")).digest())
            else:
                digest_parts.append((type(value).__name__, repr(value)))

        return tuple(digest_parts)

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

        root_path = getattr(pykeramics_location, "path", None)
        if root_path is None:
            return str(pykeramics_location)

        try:
            visited = 0
            while not root_path.is_root() and visited < 4096:
                next_path = root_path.new_with_parent_directory()
                if next_path == root_path:
                    break
                root_path = next_path
                visited += 1
            root_location = pykeramics_location.new_with_parent(root_path)
            return str(root_location)
        except (AttributeError, RuntimeError):
            return str(pykeramics_location)

    def _GetFileObjectCacheIdentifier(self, path_spec, visited_mount_points=None):
        """Determines the file object cache identifier for the path specification.

        Args:
          path_spec (PathSpec): path specification.
          visited_mount_points (Optional[set[str]]): mount point identifiers
              already visited while resolving mount chains.

        Returns:
          object: collision-resistant identifier of the file object.
        """
        if path_spec.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            mount_point = getattr(path_spec, "identifier", None)
            if mount_point:
                if visited_mount_points is None:
                    visited_mount_points = set()
                if mount_point not in visited_mount_points:
                    mounted_path_spec = self.GetMountPoint(mount_point)
                    if mounted_path_spec is not None:
                        visited_mount_points.add(mount_point)
                        return self._GetFileObjectCacheIdentifier(
                            mounted_path_spec,
                            visited_mount_points=visited_mount_points,
                        )

        get_own_comparable_key = getattr(path_spec, "GetOwnComparableKey", None)
        if get_own_comparable_key is not None:
            parent_identifier = None
            if path_spec.parent is not None:
                parent_identifier = self._GetFileObjectCacheIdentifier(
                    path_spec.parent,
                    visited_mount_points=visited_mount_points,
                )
            type_indicator, own_key = get_own_comparable_key()
            if type_indicator in self._CREDENTIAL_ATTRIBUTES_BY_TYPE:
                credential_digest = self._GetCredentialDigest(path_spec)
                return (parent_identifier, type_indicator, own_key, credential_digest)
            return (parent_identifier, type_indicator, own_key)

        get_comparable_tuple = getattr(path_spec, "GetComparableTuple", None)
        if get_comparable_tuple is not None:
            return get_comparable_tuple()

        return path_spec.comparable

    def _InvalidateMountPointCache(self, mount_point):
        """Removes cached entries that reference an unresolved mount point.

        Args:
          mount_point (str): mount point identifier.
        """
        mount_comparable = (
            f"type: {definitions.TYPE_INDICATOR_MOUNT:s}, "
            f"identifier: {mount_point:s}\n"
        )

        def _ContainsMount(value):
            if isinstance(value, tuple):
                if (
                    len(value) == 3
                    and value[1] == definitions.TYPE_INDICATOR_MOUNT
                    and value[2] == mount_comparable
                ):
                    return True
                return any(_ContainsMount(item) for item in value)
            return False

        for cache in (self._file_object_cache, self._file_system_cache):
            stale_keys = [key for key in list(cache.keys()) if _ContainsMount(key)]
            for key in stale_keys:
                cache.pop(key, None)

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
        else:
            extra_attribute_names = self._FILE_SYSTEM_CACHE_ATTRIBUTES.get(
                path_spec.type_indicator, ()
            )
            extra_values = tuple(
                getattr(path_spec, attribute_name, None)
                for attribute_name in extra_attribute_names
            )
            if path_spec.type_indicator in self._CREDENTIAL_ATTRIBUTES_BY_TYPE:
                extra_values += (self._GetCredentialDigest(path_spec),)

        return (parent_identifier, path_spec.type_indicator, extra_values)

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
