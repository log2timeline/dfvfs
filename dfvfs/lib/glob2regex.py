"""Glob to regular expression conversion."""

import fnmatch


def Glob2Regex(glob_pattern):
    """Converts a glob pattern to a regular expression.

    This function supports basic glob patterns that consist of:
    *       matches everything
    ?       matches any single character
    [seq]   matches any character in sequence
    [!seq]  matches any character not in sequence

    Args:
      glob_pattern (str): glob pattern.

    Returns:
      str: regular expression pattern.

    Raises:
      ValueError: if the glob pattern cannot be converted.
    """
    if not glob_pattern:
        raise ValueError("Missing glob pattern.")

    fnmatch_regex = fnmatch.translate(glob_pattern)

    for suffix in (r")\Z", r")\z"):
        if fnmatch_regex.endswith(suffix):
            fnmatch_regex = fnmatch_regex[: -len(suffix)]
            break

    if fnmatch_regex.startswith("(?s:"):
        fnmatch_regex = fnmatch_regex[len("(?s:") :]

    return fnmatch_regex
