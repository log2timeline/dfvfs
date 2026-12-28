"""Helper function for BitLocker Drive Encryption (BDE) support."""


def BDEOpenVolume(bde_volume, path_spec, file_object, key_chain):
    """Opens the BDE volume using the path specification.

    Args:
      bde_volume (pybde.volume): BDE volume.
      path_spec (PathSpec): path specification.
      file_object (FileIO): file-like object.
      key_chain (KeyChain): key chain.

    Raises:
      OSError: if a credential is invalid.
    """
    password = getattr(path_spec, "password", None) or key_chain.GetCredential(
        path_spec, "password"
    )
    if password:
        if isinstance(password, str) and "\x00" in password:
            raise OSError("Invalid password value.")
        try:
            bde_volume.set_password(password)
        except ValueError as exception:
            raise OSError(exception)

    recovery_password = getattr(
        path_spec, "recovery_password", None
    ) or key_chain.GetCredential(path_spec, "recovery_password")
    if recovery_password:
        if isinstance(recovery_password, str) and "\x00" in recovery_password:
            raise OSError("Invalid recovery password value.")
        try:
            bde_volume.set_recovery_password(recovery_password)
        except ValueError as exception:
            raise OSError(exception)

    startup_key = getattr(path_spec, "startup_key", None) or key_chain.GetCredential(
        path_spec, "startup_key"
    )
    if startup_key:
        if isinstance(startup_key, str) and "\x00" in startup_key:
            raise OSError("Invalid startup key path.")
        try:
            bde_volume.read_startup_key(startup_key)
        except ValueError as exception:
            raise OSError(exception)

    bde_volume.open_file_object(file_object)


def BDEUnlockVolume(bde_volume, path_spec, key_chain):
    """Unlocks a BDE volume using the path specification.

    Args:
      bde_volume (pybde.volume): BDE volume.
      path_spec (PathSpec): path specification.
      key_chain (KeyChain): key chain.

    Returns:
      bool: True if the volume is unlocked, False otherwise.
    """
    is_locked = bde_volume.is_locked()
    if is_locked:
        password = getattr(path_spec, "password", None) or key_chain.GetCredential(
            path_spec, "password"
        )
        if password:
            if isinstance(password, str) and "\x00" in password:
                return False
            try:
                bde_volume.set_password(password)
            except (OSError, ValueError):
                return False

        recovery_password = getattr(
            path_spec, "recovery_password", None
        ) or key_chain.GetCredential(path_spec, "recovery_password")
        if recovery_password:
            if isinstance(recovery_password, str) and "\x00" in recovery_password:
                return False
            try:
                bde_volume.set_recovery_password(recovery_password)
            except (OSError, ValueError):
                return False

        startup_key = getattr(
            path_spec, "startup_key", None
        ) or key_chain.GetCredential(path_spec, "startup_key")
        if startup_key:
            if isinstance(startup_key, str) and "\x00" in startup_key:
                return False
            try:
                bde_volume.read_startup_key(startup_key)
            except (OSError, ValueError):
                return False

        is_locked = not bde_volume.unlock()

    return not is_locked
