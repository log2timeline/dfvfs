"""The VMDK image file-like object."""

from dfvfs.file_io import file_object_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.lib import vmdk_helper
from dfvfs.resolver import resolver


class VMDKFile(file_object_io.FileObjectIO):
    """File input/output (IO) object using pyvmdk."""

    _SIZE_METHOD_NAME = "get_media_size"

    def __init__(self, resolver_context, path_spec):
        """Initializes a file input/output (IO) object.

        Args:
          resolver_context (Context): resolver context.
          path_spec (PathSpec): a path specification.
        """
        super().__init__(resolver_context, path_spec)
        self._parent_vmdk_handles = []

    def _Close(self):
        """Closes the file-like object."""
        super()._Close()

        for vmdk_handle in self._parent_vmdk_handles:
            vmdk_handle.close()

        self._parent_vmdk_handles = []

    def _OpenFileObject(self, path_spec):
        """Opens the file-like object defined by path specification.

        Args:
          path_spec (PathSpec): path specification.

        Returns:
          pyvmdk.handle: a file-like object.

        Raises:
          OSError: if the file-like object could not be opened.
          PathSpecError: if the path specification is incorrect.
        """
        if not path_spec.HasParent():
            raise errors.PathSpecError("Unsupported path specification without parent.")

        parent_path_spec = path_spec.parent
        if parent_path_spec.type_indicator == definitions.TYPE_INDICATOR_MOUNT:
            parent_path_spec = resolver.Resolver.ResolveMountPoint(
                parent_path_spec,
                resolver_context=self._resolver_context,
                preserve_os_mount=True,
            )

        parent_location = getattr(parent_path_spec, "location", None)
        if not parent_location:
            raise errors.PathSpecError(
                "Unsupported parent path specification without location."
            )

        file_system = resolver.Resolver.OpenFileSystem(
            parent_path_spec, resolver_context=self._resolver_context
        )
        vmdk_handle = vmdk_helper.VMDKOpenHandle(
            self._resolver_context, file_system, parent_path_spec
        )

        succeeded = False
        try:
            self._parent_vmdk_handles = vmdk_helper.VMDKOpenParentImages(
                self._resolver_context, file_system, parent_path_spec, vmdk_handle
            )
            succeeded = True
        finally:
            if not succeeded:
                vmdk_handle.close()

        return vmdk_handle
