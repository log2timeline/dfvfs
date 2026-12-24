"""Helper functions for storage media image path resolution."""

from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory

# File-entry identity properties that override location lookups in inode- and
# MFT-backed file systems and therefore must not be copied to sibling files.
_FILE_ENTRY_IDENTITY_PROPERTIES = frozenset(
    ["identifier", "inode", "mft_attribute", "mft_entry"]
)


def GetPathSpecIndex(path_spec, attribute_name, location_prefix):
    """Retrieves a zero-based volume or entry index from a path specification.

    Args:
      path_spec (PathSpec): path specification.
      attribute_name (str): name of the numeric index attribute.
      location_prefix (str): location prefix preceding the 1-based index.

    Returns:
      int: zero-based index or None if not available or negative.
    """
    index = getattr(path_spec, attribute_name, None)
    if index is not None:
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            return None
        return index

    location = getattr(path_spec, "location", None)
    if not isinstance(location, str) or not location.startswith(location_prefix):
        return None

    suffix = location[len(location_prefix) :]
    if not suffix.isascii() or not suffix.isdigit():
        return None

    try:
        index = int(suffix, 10) - 1
    except ValueError:
        return None
    if index < 0:
        return None

    return index


def NewSiblingPathSpec(
    file_system, path_spec, sibling_filename=None, sibling_location=None
):
    """Creates a path specification for a sibling file next to path_spec.

    Args:
      file_system (FileSystem): file system of the source path specification.
      path_spec (PathSpec): source path specification.
      sibling_filename (Optional[str]): sanitized filename of the sibling file.
      sibling_location (Optional[str]): full location of the sibling file.

    Returns:
      PathSpec: sibling path specification.

    Raises:
      PathSpecError: if the source path specification lacks a usable location or
          neither sibling_filename nor sibling_location is provided.
    """
    if sibling_location is None:
        if not sibling_filename:
            raise errors.PathSpecError("Missing sibling filename and location.")

        location = getattr(path_spec, "location", None)
        if not isinstance(location, str) or not location:
            raise errors.PathSpecError(
                "Unsupported path specification without location."
            )

        separator = file_system.PATH_SEPARATOR
        stripped_location = location.rstrip(separator)
        if not stripped_location:
            raise errors.PathSpecError(
                "Unsupported path specification without filename."
            )

        prefix, found_separator, _ = stripped_location.rpartition(separator)
        if found_separator:
            sibling_location = f"{prefix:s}{separator:s}{sibling_filename:s}"
        else:
            sibling_location = sibling_filename

    # Note that we do not want to set keyword arguments when not used because
    # the path specification base class checks for unused keyword arguments.
    kwargs = path_spec_factory.Factory.GetProperties(path_spec)
    for property_name in _FILE_ENTRY_IDENTITY_PROPERTIES:
        kwargs.pop(property_name, None)

    kwargs["location"] = sibling_location
    if path_spec.parent is not None:
        kwargs["parent"] = path_spec.parent

    return path_spec_factory.Factory.NewPathSpec(path_spec.type_indicator, **kwargs)


def SanitizeImageFilename(filename, error_message="Unsupported image filename."):
    """Sanitizes an untrusted extent or parent image filename.

    Only the final path segment is kept so that sibling and parent images are
    always looked up next to the descriptor file.

    Args:
      filename (str): raw filename read from an image header or descriptor.
      error_message (Optional[str]): error message if the filename is invalid.

    Returns:
      str: sanitized filename.

    Raises:
      OSError: if the filename is missing or unsupported.
    """
    if not isinstance(filename, str) or not filename or "\x00" in filename:
        raise OSError(error_message)

    normalized_filename = filename.replace("\\", "/")
    _, _, sanitized_filename = normalized_filename.rpartition("/")

    if sanitized_filename in ("", ".", "..") or ":" in sanitized_filename:
        raise OSError(error_message)

    return sanitized_filename
