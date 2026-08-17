"""The ZIP archive file path specification implementation."""

from dfvfs.lib import definitions
from dfvfs.path import factory
from dfvfs.path import location_path_spec


class ZipPathSpec(location_path_spec.ParentLocationPathSpec):
    """ZIP archive file path specification.

    Attributes:
      archive_path (str): path as stored in the ZIP archive.
    """

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ZIP

    def __init__(self, archive_path=None, location=None, parent=None, **kwargs):
        """Initializes a path specification.

        Note that the zip file path specification must have a parent.

        Args:
          archive_path (Optional[str]): path as stored in the ZIP archive.
          location (Optional[str]): ZIP file internal location string prefixed
              with a path separator character.
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when location or parent is not set.
        """
        super().__init__(location=location, parent=parent, **kwargs)
        self.archive_path = archive_path

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, tuple[str, Optional[str]]]: type indicator, location, and
              archive path.
        """
        return (self.type_indicator, (self.location, self.archive_path))

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        sub_comparable_parts = [f"location: {self.location:s}"]
        if self.archive_path is not None:
            sub_comparable_parts.append(f"archive path: {self.archive_path:s}")

        return self._GetComparable(
            sub_comparable_string=", ".join(sub_comparable_parts)
        )


factory.Factory.RegisterPathSpec(ZipPathSpec)
