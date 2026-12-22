"""The path specification resolver."""

import os

from dfvfs.credentials import keychain
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import os_path_spec
from dfvfs.path import path_spec
from dfvfs.resolver import context


class Resolver:
    """Path specification resolver."""

    _resolver_context = context.Context()
    _resolver_helpers_manager = None

    key_chain = keychain.KeyChain()

    @classmethod
    def _GetResolverHelper(cls, type_indicator):
        """Retrieves the path specification resolver helper for the specified type.

        Args:
          type_indicator (str): type indicator.

        Returns:
          ResolverHelper: a resolver helper.
        """
        if not cls._resolver_helpers_manager:
            # Delay the import of the resolver helpers manager to prevent circular
            # imports.

            # pylint: disable=import-outside-toplevel
            from dfvfs.resolver_helpers import (
                manager,
            )

            cls._resolver_helpers_manager = manager.ResolverHelperManager

        return cls._resolver_helpers_manager.GetHelper(type_indicator)

    @classmethod
    def _ResolveMountPoint(
        cls,
        path_spec_object,
        resolver_context,
        preserve_os_mount=False,
        visited_mount_points=None,
    ):
        """Resolves a mount path specification to its mounted target path spec.

        Also resolves OS path specifications parented by a mount path
        specification and verifies that the target stays within the mounted
        directory.

        Args:
          path_spec_object (PathSpec): path specification.
          resolver_context (Context): resolver context.
          preserve_os_mount (Optional[bool]): True to keep an OSPathSpec
              parented by a MountPathSpec after validating confinement.
          visited_mount_points (Optional[set[str]]): mount point identifiers
              already visited while resolving chained mount points.

        Returns:
          PathSpec: resolved path specification.

        Raises:
          AccessError: if a mounted OS path specification resolves outside
              its mount point.
          MountPointError: if the mount point specified in the path specification
              does not exist, is circular, or is unsupported.
          PathSpecError: if the mount path specification is incorrect.
        """
        if visited_mount_points is None:
            visited_mount_points = set()
        while path_spec_object.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            if path_spec_object.HasParent():
                raise errors.PathSpecError(
                    "Unsupported mount path specification with parent."
                )

            mount_point = getattr(path_spec_object, "identifier", None)
            if not mount_point:
                raise errors.PathSpecError(
                    "Unsupported path specification without mount point identifier."
                )

            if mount_point in visited_mount_points:
                raise errors.MountPointError(
                    f"Circular mount point reference: {mount_point:s}"
                )
            visited_mount_points.add(mount_point)

            mounted_path_spec = resolver_context.GetMountPoint(mount_point)
            if not mounted_path_spec:
                raise errors.MountPointError(f"No such mount point: {mount_point:s}")

            path_spec_object = mounted_path_spec

        if (
            path_spec_object.type_indicator == definitions.TYPE_INDICATOR_OS
            and path_spec_object.HasParent()
            and path_spec_object.parent.type_indicator
            == definitions.TYPE_INDICATOR_MOUNT
        ):
            if preserve_os_mount:
                cls._ResolveMountPoint(
                    path_spec_object,
                    resolver_context,
                    preserve_os_mount=False,
                    visited_mount_points=set(visited_mount_points),
                )
                return path_spec_object

            mount_path_spec = cls._ResolveMountPoint(
                path_spec_object.parent,
                resolver_context,
                visited_mount_points=visited_mount_points,
            )
            if (
                mount_path_spec.type_indicator != definitions.TYPE_INDICATOR_OS
                or mount_path_spec.parent
            ):
                raise errors.MountPointError(
                    "Unsupported mount point path specification."
                )

            location = getattr(path_spec_object, "location", None)
            if location is None:
                raise errors.PathSpecError("Path specification missing location.")

            if not location.startswith(os.path.sep):
                raise errors.AccessError(
                    f"Location: {path_spec_object.location:s} outside mount point."
                )

            mount_path = mount_path_spec.location
            if mount_path and mount_path[-1] == os.path.sep:
                mount_path = mount_path[:-1]

            resolved_mount_path = os.path.realpath(mount_path_spec.location)
            joined_location = "".join([mount_path, location])
            resolved_location = os.path.realpath(joined_location)

            try:
                common_path = os.path.commonpath(
                    [resolved_mount_path, resolved_location]
                )
            except ValueError:
                common_path = ""

            if common_path != resolved_mount_path:
                raise errors.AccessError(
                    f"Location: {path_spec_object.location:s} outside mount point."
                )

            stripped_location = location.rstrip(os.path.sep)
            stripped_joined_location = joined_location.rstrip(os.path.sep)
            if (
                stripped_location
                and stripped_joined_location
                and os.path.islink(stripped_joined_location)
            ):
                joined_parent, link_name = os.path.split(stripped_joined_location)
                if not link_name or link_name in (".", ".."):
                    raise errors.AccessError(
                        f"Location: {path_spec_object.location:s} outside mount point."
                    )

                resolved_parent = os.path.realpath(joined_parent or os.path.sep)
                try:
                    parent_common_path = os.path.commonpath(
                        [resolved_mount_path, resolved_parent]
                    )
                except ValueError:
                    parent_common_path = ""

                if parent_common_path != resolved_mount_path:
                    raise errors.AccessError(
                        f"Location: {path_spec_object.location:s} outside mount point."
                    )

                target_location = os.path.join(resolved_parent, link_name)
            else:
                target_location = resolved_location

            return os_path_spec.OSPathSpec(location=target_location)

        return path_spec_object

    @classmethod
    def ResolveMountPoint(
        cls, path_spec_object, resolver_context=None, preserve_os_mount=False
    ):
        """Resolves a mount path specification to its mounted target path spec.

        Args:
          path_spec_object (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built in context which is not multi process safe.
          preserve_os_mount (Optional[bool]): True to keep an OSPathSpec
              parented by a MountPathSpec after validating confinement.

        Returns:
          PathSpec: resolved path specification.

        Raises:
          AccessError: if a mounted OS path specification resolves outside
              its mount point.
          MountPointError: if the mount point specified in the path specification
              does not exist, is circular, or is unsupported.
          PathSpecError: if the mount path specification is incorrect.
        """
        if resolver_context is None:
            resolver_context = cls._resolver_context

        return cls._ResolveMountPoint(
            path_spec_object,
            resolver_context,
            preserve_os_mount=preserve_os_mount,
        )

    @classmethod
    def OpenFileEntry(cls, path_spec_object, resolver_context=None):
        """Opens a file entry object defined by path specification.

        Args:
          path_spec_object (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built in context which is not multi process safe.

        Returns:
          FileEntry: file entry or None if the path specification could not be
              resolved.

        Raises:
          AccessError: if access to the path specification was denied.
          MountPointError: if the mount point specified in the path specification
              does not exist.
          PathSpecError: if the path specification is incorrect.
          TypeError: if the path specification type is unsupported.
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Unsupported path specification type.")

        if resolver_context is None:
            resolver_context = cls._resolver_context

        unwrapped_path_spec = cls._ResolveMountPoint(
            path_spec_object, resolver_context, preserve_os_mount=True
        )
        if (
            unwrapped_path_spec.type_indicator == definitions.TYPE_INDICATOR_OS
            and unwrapped_path_spec.HasParent()
            and unwrapped_path_spec.parent.type_indicator
            == definitions.TYPE_INDICATOR_MOUNT
        ):
            resolved_path_spec = cls._ResolveMountPoint(
                unwrapped_path_spec, resolver_context
            )
            file_system = cls.OpenFileSystem(
                resolved_path_spec, resolver_context=resolver_context
            )
            return file_system.GetFileEntryByPathSpec(unwrapped_path_spec)

        file_system = cls.OpenFileSystem(
            unwrapped_path_spec, resolver_context=resolver_context
        )
        return file_system.GetFileEntryByPathSpec(unwrapped_path_spec)

    @classmethod
    def OpenFileObject(cls, path_spec_object, resolver_context=None):
        """Opens a file-like object defined by path specification.

        Args:
          path_spec_object (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built in context which is not multi process safe.

        Returns:
          FileIO: file-like object or None if the path specification could not
              be resolved.

        Raises:
          AccessError: if access to the file object was denied.
          BackEndError: if the file object cannot be opened.
          MountPointError: if the mount point specified in the path specification
              does not exist.
          PathSpecError: if the path specification is incorrect.
          TypeError: if the path specification type is unsupported.
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Unsupported path specification type.")

        if resolver_context is None:
            resolver_context = cls._resolver_context

        path_spec_object = cls._ResolveMountPoint(path_spec_object, resolver_context)

        file_object = resolver_context.GetFileObject(path_spec_object)
        if not file_object:
            resolver_helper = cls._GetResolverHelper(path_spec_object.type_indicator)
            file_object = resolver_helper.NewFileObject(
                resolver_context, path_spec_object
            )

            try:
                file_object.Open()
            except (OSError, ValueError) as exception:
                raise errors.BackEndError(
                    f"Unable to open file object with error: {exception!s}"
                )

            resolver_context.CacheFileObject(path_spec_object, file_object)

        return file_object

    @classmethod
    def OpenFileSystem(cls, path_spec_object, resolver_context=None):
        """Opens a file system object defined by path specification.

        Args:
          path_spec_object (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built in context which is not multi process safe.

        Returns:
          FileSystem: file system or None if the path specification could not
              be resolved or has no file system object.

        Raises:
          AccessError: if the access to open the file system was denied.
          BackEndError: if the file system cannot be opened.
          MountPointError: if the mount point specified in the path specification
              does not exist.
          PathSpecError: if the path specification is incorrect.
          TypeError: if the path specification type is unsupported.
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Unsupported path specification type.")

        if resolver_context is None:
            resolver_context = cls._resolver_context

        path_spec_object = cls._ResolveMountPoint(path_spec_object, resolver_context)

        file_system = resolver_context.GetFileSystem(path_spec_object)
        if not file_system:
            resolver_helper = cls._GetResolverHelper(path_spec_object.type_indicator)
            file_system = resolver_helper.NewFileSystem(
                resolver_context, path_spec_object
            )

            try:
                file_system.Open()
            except (OSError, ValueError) as exception:
                raise errors.BackEndError(
                    f"Unable to open file system with error: {exception!s}"
                )

            resolver_context.CacheFileSystem(path_spec_object, file_system)

        return file_system


context.Context.SetDefaultKeyChain(Resolver.key_chain)
