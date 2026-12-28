"""Helper functions for EWF image support."""

from dfvfs.lib import errors
from dfvfs.lib import image_helper


def EWFGlobPathSpec(file_system, path_spec):
    """Globs for path specifications according to the EWF naming schema.

    Args:
      file_system (FileSystem): file system.
      path_spec (PathSpec): path specification.

    Returns:
      list[PathSpec]: path specifications that match the glob.

    Raises:
      PathSpecError: if the path specification is invalid.
    """
    if not path_spec.HasParent():
        raise errors.PathSpecError("Unsupported path specification without parent.")

    parent_path_spec = path_spec.parent

    parent_location = getattr(parent_path_spec, "location", None)
    if (
        not isinstance(parent_location, str)
        or not parent_location
        or "\x00" in parent_location
    ):
        raise errors.PathSpecError(
            "Unsupported parent path specification without location."
        )

    parent_location, dot, segment_extension = parent_location.rpartition(".")
    if not dot or not segment_extension:
        raise errors.PathSpecError(
            (
                f"Unsupported parent path specification invalid segment file "
                f"extension: {segment_extension:s}"
            )
        )

    segment_extension_start = segment_extension[0]
    segment_extension_length = len(segment_extension)

    if (
        segment_extension_length not in [3, 4]
        or not segment_extension.endswith("01")
        or (
            segment_extension_length == 3
            and segment_extension_start not in ["E", "S", "e", "s"]
        )
        or (segment_extension_length == 4 and segment_extension[:2] not in ["Ex", "ex"])
    ):
        raise errors.PathSpecError(
            (
                f"Unsupported parent path specification invalid segment file "
                f"extension: {segment_extension:s}"
            )
        )

    segment_number = 1
    segment_files = []
    while True:
        segment_location = f"{parent_location:s}.{segment_extension:s}"
        segment_path_spec = image_helper.NewSiblingPathSpec(
            file_system, parent_path_spec, sibling_location=segment_location
        )

        if not file_system.FileEntryExistsByPathSpec(segment_path_spec):
            break

        segment_files.append(segment_path_spec)

        segment_number += 1
        if segment_number <= 99:
            if segment_extension_length == 3:
                segment_extension = f"{segment_extension_start:s}{segment_number:02d}"
            elif segment_extension_length == 4:
                segment_extension = f"{segment_extension_start:s}x{segment_number:02d}"

        else:
            segment_index = segment_number - 100

            if segment_extension_start.islower():
                letter_offset = ord("a")
            else:
                letter_offset = ord("A")

            segment_index, remainder = divmod(segment_index, 26)
            third_letter = chr(letter_offset + remainder)

            segment_index, remainder = divmod(segment_index, 26)
            second_letter = chr(letter_offset + remainder)

            if segment_extension_length == 3:
                first_letter = chr(ord(segment_extension_start) + segment_index)
                if first_letter in ["[", "{"]:
                    break

                segment_extension = f"{first_letter:s}{second_letter:s}{third_letter:s}"
            elif segment_extension_length == 4:
                second_prefix_letter = chr(ord("x") + segment_index)
                if second_prefix_letter > "z":
                    break

                segment_extension = (
                    f"{segment_extension_start:s}{second_prefix_letter:s}"
                    f"{second_letter:s}{third_letter:s}"
                )

    return segment_files
