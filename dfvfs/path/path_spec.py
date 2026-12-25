"""The Virtual File System (VFS) path specification interface."""

import threading

from dfvfs.lib import definitions

_COMPARABLE_LOCAL = threading.local()


class PathSpec:
    """Path specification interface.

    Attributes:
      parent (PathSpec): parent path specification.
    """

    # pylint: disable=missing-raises-doc

    _IS_SYSTEM_LEVEL = False

    def __init__(self, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          parent (Optional[PathSpec]): parent path specification.
          kwargs (dict[str, object]): keyword arguments depending on the path
              specification.

        Raises:
          ValueError: if a derived path specification class does not define a type
              indicator or when there are unused keyword arguments.
        """
        if kwargs:
            keyword_arguments = ", ".join(kwargs)
            raise ValueError(f"Unused keyword arguments: {keyword_arguments:s}.")

        if parent is not None and not isinstance(parent, PathSpec):
            raise TypeError("Unsupported parent type.")

        super().__init__()
        self.parent = parent

        if not getattr(self, "TYPE_INDICATOR", None):
            raise ValueError("Missing type indicator.")

    def __eq__(self, other):
        """Determines if the path specification is equal to the other."""
        if self is other:
            return True

        return (
            isinstance(other, PathSpec)
            and self.GetComparableTuple() == other.GetComparableTuple()
        )

    def __hash__(self):
        """Returns the hash of a path specification."""
        return hash(self.GetComparableTuple())

    def _GetComparable(self, sub_comparable_string=""):
        """Retrieves the comparable representation.

        This is a convenience function for constructing comparables.

        Args:
          sub_comparable_string (str): sub comparable string.

        Returns:
          str: comparable representation of the path specification.
        """
        string_parts = []

        if not getattr(_COMPARABLE_LOCAL, "skip_parent", False) and (
            self.parent is not None
        ):
            ancestors = []
            visited = {id(self)}
            current = self.parent
            while current is not None:
                node_identifier = id(current)
                if node_identifier in visited:
                    raise ValueError("Circular path specification parent reference.")
                visited.add(node_identifier)
                ancestors.append(current)
                current = getattr(current, "parent", None)

            previous = getattr(_COMPARABLE_LOCAL, "skip_parent", False)
            _COMPARABLE_LOCAL.skip_parent = True
            try:
                for ancestor in reversed(ancestors):
                    string_parts.append(getattr(ancestor, "comparable", ""))
            finally:
                _COMPARABLE_LOCAL.skip_parent = previous

        string_parts.append(f"type: {self.type_indicator:s}")

        if sub_comparable_string:
            string_parts.append(f", {sub_comparable_string:s}")
        string_parts.append("\n")

        return "".join(string_parts)

    def GetComparableTuple(self):
        """Retrieves a structured, collision-resistant key for the path spec.

        Unlike the flat comparable string, this tuple separates each parent
        level and type indicator so embedded newlines in a location cannot
        collide with a nested path specification.

        Returns:
          tuple: nested tuple representing this path specification.
        """
        chain = []
        visited = set()
        current = self
        while current is not None:
            node_identifier = id(current)
            if node_identifier in visited:
                raise ValueError("Circular path specification parent reference.")
            visited.add(node_identifier)
            chain.append(current)
            current = current.parent

        return tuple(node.GetOwnComparableKey() for node in reversed(chain))

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, object]: type indicator and key for this path specification
              level without its parent chain.
        """
        previous = getattr(_COMPARABLE_LOCAL, "skip_parent", False)
        _COMPARABLE_LOCAL.skip_parent = True
        try:
            own_comparable = self.comparable
        finally:
            _COMPARABLE_LOCAL.skip_parent = previous

        return (self.type_indicator, own_comparable)

    @property
    def comparable(self):
        """str: comparable representation of the path specification."""
        return self._GetComparable()

    @property
    def type_indicator(self):
        """str: type indicator."""
        # pylint: disable=no-member
        return self.TYPE_INDICATOR

    def CopyToDict(self):
        """Copies the path specification to a dictionary.

        Returns:
          dict[str, object]: path specification attributes.
        """
        chain = []
        visited = set()
        current = self
        while current is not None:
            node_identifier = id(current)
            if node_identifier in visited:
                raise ValueError("Circular path specification parent reference.")
            visited.add(node_identifier)
            chain.append(current)
            current = getattr(current, "parent", None)

        parent_dict = None
        for node in reversed(chain):
            node_dict = {}
            for attribute_name, attribute_value in node.__dict__.items():
                if attribute_value is None:
                    continue

                if attribute_name == "parent":
                    node_dict["parent"] = parent_dict
                else:
                    node_dict[attribute_name] = attribute_value

            parent_dict = node_dict

        return parent_dict

    def HasParent(self):
        """Determines if the path specification has a parent.

        Returns:
          bool: True if the path specification has a parent.
        """
        return self.parent is not None

    def IsFileSystem(self):
        """Determines if the path specification is a file system.

        Returns:
          bool: True if the path specification is a file system.
        """
        return self.type_indicator in definitions.FILE_SYSTEM_TYPE_INDICATORS

    def IsSystemLevel(self):
        """Determines if the path specification is at system-level.

        System-level is an indication used if the path specification is
        handled by the operating system and should not have a parent.

        Returns:
          bool: True if the path specification is at system-level.
        """
        return getattr(self, "_IS_SYSTEM_LEVEL", False)

    def IsVolumeSystem(self):
        """Determines if the path specification is a volume system.

        Returns:
          bool: True if the path specification is a volume system.
        """
        return self.type_indicator in definitions.VOLUME_SYSTEM_TYPE_INDICATORS

    def IsVolumeSystemRoot(self):
        """Determines if the path specification is the root of a volume system.

        Returns:
          bool: True if the path specification is the root of a volume system.
        """
        return self.IsVolumeSystem() and getattr(self, "location", None) == "/"


class ParentOnlyPathSpec(PathSpec):
    """Base class for path specifications that only require a parent."""

    def __init__(self, parent=None, **kwargs):
        """Initializes a path specification.

        Args:
          parent (Optional[PathSpec]): parent path specification.

        Raises:
          ValueError: when parent is not set.
        """
        if not parent:
            raise ValueError("Missing parent value.")

        super().__init__(parent=parent, **kwargs)

    def GetOwnComparableKey(self):
        """Retrieves a collision-resistant key for this path spec level only.

        Returns:
          tuple[str, None]: type indicator and None.
        """
        return (self.type_indicator, None)
