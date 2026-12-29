"""Helper function for Core Storage (CS) support."""

from dfvfs.lib import image_helper


def CSPathSpecGetVolumeIndex(path_spec):
    """Retrieves the volume index from the path specification.

    Args:
      path_spec (PathSpec): path specification.

    Returns:
      int: volume index or None if not available.
    """
    return image_helper.GetPathSpecIndex(path_spec, "volume_index", "/cs")


def CSOpenVolume(fvde_volume, path_spec, file_object, key_chain):
    """Opens the Core Storage volume using the path specification.

    Args:
      fvde_volume (pyfvde.volume): Core Storage volume.
      path_spec (PathSpec): path specification.
      file_object (FileIO): file-like object.
      key_chain (KeyChain): key chain.
    """
    encrypted_root_plist = getattr(
        path_spec, "encrypted_root_plist", None
    ) or key_chain.GetCredential(path_spec, "encrypted_root_plist")
    if encrypted_root_plist:
        if isinstance(encrypted_root_plist, str) and "\x00" in encrypted_root_plist:
            raise OSError("Invalid encrypted root plist path.")
        try:
            fvde_volume.read_encrypted_root_plist(encrypted_root_plist)
        except ValueError as exception:
            raise OSError(exception)

    fvde_volume.open_file_object(file_object)


def CSUnlockLogicalVolume(fvde_logical_volume, path_spec, key_chain):
    """Unlocks a Core Storage logical volume using the path specification.

    Args:
      fvde_logical_volume (pyfvde.logical_volume): Core Storage logical volume.
      path_spec (PathSpec): path specification.
      key_chain (KeyChain): key chain.

    Returns:
      bool: True if the volume is unlocked, False otherwise.
    """
    is_locked = fvde_logical_volume.is_locked()
    if is_locked:
        password = getattr(path_spec, "password", None) or key_chain.GetCredential(
            path_spec, "password"
        )
        if password:
            if isinstance(password, str) and "\x00" in password:
                return False
            try:
                fvde_logical_volume.set_password(password)
            except ValueError:
                return False

        recovery_password = getattr(
            path_spec, "recovery_password", None
        ) or key_chain.GetCredential(path_spec, "recovery_password")
        if recovery_password:
            if isinstance(recovery_password, str) and "\x00" in recovery_password:
                return False
            try:
                fvde_logical_volume.set_recovery_password(recovery_password)
            except ValueError:
                return False

        is_locked = not fvde_logical_volume.unlock()

    return not is_locked
