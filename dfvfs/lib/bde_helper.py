"""Helper function for BitLocker Drive Encryption (BDE) support."""

_BDE_LOCATION_PREFIX = "/bde"
_BDE_LOCATION_PREFIX_LENGTH = len(_BDE_LOCATION_PREFIX)


def BDEOpenVolume(bde_volume, path_spec, file_object, key_chain):
    """Opens the BDE volume using the path specification.

    Args:
      bde_volume (pybde.volume): BDE volume.
      path_spec (PathSpec): path specification.
      file_object (FileIO): file-like object.
      key_chain (KeyChain): key chain.
    """
    password = getattr(path_spec, "password", None) or key_chain.GetCredential(
        path_spec, "password"
    )
    if password:
        bde_volume.set_password(password)

    recovery_password = getattr(
        path_spec, "recovery_password", None
    ) or key_chain.GetCredential(path_spec, "recovery_password")
    if recovery_password:
        bde_volume.set_recovery_password(recovery_password)

    startup_key = getattr(path_spec, "startup_key", None) or key_chain.GetCredential(
        path_spec, "startup_key"
    )
    if startup_key:
        bde_volume.read_startup_key(startup_key)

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
            bde_volume.set_password(password)

        recovery_password = getattr(
            path_spec, "recovery_password", None
        ) or key_chain.GetCredential(path_spec, "recovery_password")
        if recovery_password:
            bde_volume.set_recovery_password(recovery_password)

        startup_key = getattr(
            path_spec, "startup_key", None
        ) or key_chain.GetCredential(path_spec, "startup_key")
        if startup_key:
            bde_volume.read_startup_key(startup_key)

        is_locked = not bde_volume.unlock()

    return not is_locked


def BDEVolumeMatchesPathSpec(bde_volume, path_spec):
    """Determines if a BDE volume matches the path specification.

    BDE path specifications without a location refer to the BDE volume. A BDE
    path specification location can be "/bde1" or "/bde{GUID}", where GUID
    is the volume identifier of the BDE volume.

    Args:
      bde_volume (pybde.volume): BDE volume.
      path_spec (PathSpec): path specification.

    Returns:
      bool: True if the BDE volume matches the path specification.
    """
    location = getattr(path_spec, "location", None)
    if location is None:
        return True

    if not location.startswith(_BDE_LOCATION_PREFIX):
        return False

    location_suffix = location[_BDE_LOCATION_PREFIX_LENGTH:]
    if location_suffix == "1":
        return True

    if (
        len(location_suffix) > 2
        and location_suffix[0] == "{"
        and location_suffix[-1] == "}"
    ):
        return bde_volume.identifier == location_suffix[1:-1]

    return False
