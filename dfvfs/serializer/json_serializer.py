"""The JSON serializer object implementation."""

import base64
import binascii
import json

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import path_spec
from dfvfs.serializer import serializer

_MAXIMUM_PARENT_DEPTH = 256


class _PathSpecJsonDecoder(json.JSONDecoder):
    """Path specification JSON decoder."""

    _BYTES_PROPERTY_NAMES = frozenset(["initialization_vector", "key"])

    _CLASS_TYPES = frozenset(["PathSpec"])

    _KERAMICS_VFS_TYPES_BY_LABEL = None

    _INTEGER_PROPERTY_NAMES = frozenset(
        [
            "entry_index",
            "inode",
            "mft_attribute",
            "mft_entry",
            "part_index",
            "range_offset",
            "range_size",
            "row_index",
            "sector_size",
            "start_offset",
            "store_index",
            "volume_index",
        ]
    )

    _SCALAR_VALUE_TYPES = (bool, bytes, float, int, str)

    _STRING_PROPERTY_NAMES = frozenset(
        [
            "cipher_mode",
            "column_name",
            "compression_method",
            "data_stream",
            "encoding_method",
            "encrypted_root_plist",
            "encryption_method",
            "location",
            "password",
            "recovery_password",
            "startup_key",
            "table_name",
        ]
    )

    def __init__(self, *args, **kargs):
        """Initializes a path specification JSON decoder."""
        super().__init__(*args, object_hook=self._ConvertDictToObject, **kargs)

    def _ConvertDictToObject(self, json_dict):
        """Converts a JSON dict into a path specification object.

        The dictionary of the JSON serialized objects consists of:
        {
            '__type__': 'PathSpec'
            'type_indicator': 'OS'
            'parent': { ... }
            ...
        }

        Here '__type__' indicates the object base type in this case this should
        be 'PathSpec'. The rest of the elements of the dictionary make up the
        path specification object properties. Note that json_dict is a dict of
        dicts and the _ConvertDictToObject method will be called for every dict.
        That is how the path specification parent objects are created.

        Args:
          json_dict (dict[str, object]): JSON serialized objects.

        Returns:
          PathSpec|bytes: a path specification or decoded bytes value.

        Raises:
          TypeError: if the JSON serialized object does not contain a valid
              '__type__', 'type_indicator', or property value.
        """
        # Use __type__ to indicate the object class type.
        class_type = json_dict.get("__type__")

        if class_type == "bytes":
            encoded_value = json_dict.get("value")
            if not isinstance(encoded_value, str):
                raise TypeError("Invalid serialized bytes value.")
            try:
                return base64.b64decode(encoded_value.encode("ascii"), validate=True)
            except (UnicodeEncodeError, binascii.Error) as exception:
                raise TypeError(
                    f"Invalid serialized bytes value with error: {exception!s}"
                )

        if class_type == "KeramicsVfsLocation":
            layers = json_dict.get("layers")
            if not isinstance(layers, list) or not layers:
                raise TypeError("Invalid serialized KeramicsVfsLocation value.")
            if len(layers) > _MAXIMUM_PARENT_DEPTH:
                raise ValueError("Maximum Keramics VFS location layer depth exceeded.")
            try:
                # pylint: disable=import-outside-toplevel
                from pykeramics import vfs as pykeramics_vfs
            except ImportError as exception:
                raise TypeError(
                    f"Unable to decode KeramicsVfsLocation without pykeramics: "
                    f"{exception!s}"
                )

            vfs_type_by_label = self._GetKeramicsVfsTypesByLabel(pykeramics_vfs)

            location = None
            for layer in layers:
                if (
                    not isinstance(layer, list)
                    or len(layer) != 2
                    or not isinstance(layer[0], str)
                    or not isinstance(layer[1], str)
                ):
                    raise TypeError("Invalid serialized KeramicsVfsLocation layer.")
                vfs_type = vfs_type_by_label.get(layer[0])
                if vfs_type is None:
                    raise TypeError(f"Unsupported Keramics VFS type: {layer[0]:s}.")
                try:
                    if location is None:
                        location = pykeramics_vfs.VfsLocation.new_base_from_string(
                            vfs_type, layer[1]
                        )
                    else:
                        location = location.new_with_layer_from_string(
                            vfs_type, layer[1]
                        )
                except RuntimeError as exception:
                    raise TypeError(
                        f"Invalid serialized KeramicsVfsLocation with error: "
                        f"{exception!s}"
                    )

            return location

        if class_type not in self._CLASS_TYPES:
            raise TypeError("Missing path specification object type.")

        # Remove the class type from the JSON dict since we cannot pass it.
        del json_dict["__type__"]

        type_indicator = json_dict.pop("type_indicator", None)
        if not isinstance(type_indicator, str) or not type_indicator:
            raise TypeError("Missing or invalid path specification type indicator.")

        if "parent" in json_dict:
            parent_path_spec = json_dict["parent"]
            if parent_path_spec is not None and not isinstance(
                parent_path_spec, path_spec.PathSpec
            ):
                raise TypeError("Invalid parent path specification.")

        if "upper_path_spec" in json_dict:
            upper_path_spec = json_dict["upper_path_spec"]
            if upper_path_spec is not None and not isinstance(
                upper_path_spec, path_spec.PathSpec
            ):
                raise TypeError("Invalid upper_path_spec value.")

        if "lower_path_specs" in json_dict:
            lower_path_specs = json_dict["lower_path_specs"]
            if lower_path_specs is not None:
                if not isinstance(lower_path_specs, list) or not all(
                    isinstance(layer_path_spec, path_spec.PathSpec)
                    for layer_path_spec in lower_path_specs
                ):
                    raise TypeError("Invalid lower_path_specs value.")

        for property_name in self._STRING_PROPERTY_NAMES:
            if property_name in json_dict:
                property_value = json_dict[property_name]
                if (
                    property_name == "location"
                    and type_indicator == definitions.TYPE_INDICATOR_KERAMICS
                ):
                    if (
                        property_value is not None
                        and type(property_value).__name__ != "VfsLocation"
                    ):
                        raise TypeError(f"Invalid {property_name:s} value.")
                    continue
                if property_value is not None and not isinstance(property_value, str):
                    raise TypeError(f"Invalid {property_name:s} value.")

        for property_name in self._BYTES_PROPERTY_NAMES:
            if property_name in json_dict:
                property_value = json_dict[property_name]
                if property_value is not None and not isinstance(property_value, bytes):
                    raise TypeError(f"Invalid {property_name:s} value.")

        for property_name in self._INTEGER_PROPERTY_NAMES:
            if property_name in json_dict:
                property_value = json_dict[property_name]
                if property_value is not None and (
                    isinstance(property_value, bool)
                    or not isinstance(property_value, int)
                ):
                    raise TypeError(f"Invalid {property_name:s} value.")

        if "identifier" in json_dict:
            identifier_value = json_dict["identifier"]
            if identifier_value is not None:
                if type_indicator == definitions.TYPE_INDICATOR_MOUNT:
                    if not isinstance(identifier_value, str):
                        raise TypeError("Invalid mount identifier value.")
                elif isinstance(identifier_value, bool) or not isinstance(
                    identifier_value, int
                ):
                    raise TypeError("Invalid identifier value.")

        # Convert row_condition back to a tuple.
        if "row_condition" in json_dict:
            row_condition = json_dict["row_condition"]
            if not isinstance(row_condition, list) or len(row_condition) != 3:
                raise TypeError("Invalid row_condition value.")
            if not isinstance(row_condition[0], str) or not isinstance(
                row_condition[1], str
            ):
                raise TypeError("Invalid row_condition value.")
            if row_condition[2] is not None and not isinstance(
                row_condition[2], self._SCALAR_VALUE_TYPES
            ):
                raise TypeError("Invalid row_condition value.")
            json_dict["row_condition"] = tuple(row_condition)

        path_spec_object = path_spec_factory.Factory.NewPathSpec(
            type_indicator, **json_dict
        )

        if type_indicator == definitions.TYPE_INDICATOR_OS:
            # OSPathSpec() will change the location to an absolute path
            # here we want to preserve the original location.
            path_spec_object.location = json_dict.get("location")

        return path_spec_object

    @classmethod
    def _GetKeramicsVfsTypesByLabel(cls, pykeramics_vfs):
        """Retrieves cached mapping from Keramics VfsLocation labels to types.

        Args:
          pykeramics_vfs (module): pykeramics.vfs module.

        Returns:
          dict[str, object]: mapping from layer label to VfsType enum value.
        """
        if cls._KERAMICS_VFS_TYPES_BY_LABEL is None:
            vfs_type_by_label = {}
            for attribute_name in dir(pykeramics_vfs.VfsType):
                if attribute_name.startswith("_"):
                    continue
                vfs_type = getattr(pykeramics_vfs.VfsType, attribute_name)
                try:
                    sample = pykeramics_vfs.VfsLocation.new_base_from_string(
                        vfs_type, "/"
                    )
                    label, _, _ = sample.to_string().partition(": ")
                    vfs_type_by_label[label] = vfs_type
                except (AttributeError, RuntimeError, TypeError):
                    continue
            cls._KERAMICS_VFS_TYPES_BY_LABEL = vfs_type_by_label

        return cls._KERAMICS_VFS_TYPES_BY_LABEL


class _PathSpecJsonEncoder(json.JSONEncoder):
    """Path specification object JSON encoder."""

    def _EncodeValue(self, value):
        """Encodes a property value into a JSON-serializable representation.

        Args:
          value (object): property value.

        Returns:
          object: JSON-serializable value.

        Raises:
          ValueError: if a Keramics VFS location exceeds the maximum layer depth
              or contains a circular parent reference.
        """
        if isinstance(value, bytes):
            encoded_value = base64.b64encode(value).decode("ascii")
            return {"__type__": "bytes", "value": encoded_value}

        if type(value).__name__ == "VfsLocation" and callable(
            getattr(value, "to_string", None)
        ):
            chain = []
            visited = set()
            current = value
            while current is not None:
                node_identifier = id(current)
                if node_identifier in visited:
                    raise ValueError("Circular Keramics VFS location parent reference.")
                visited.add(node_identifier)
                if len(chain) >= _MAXIMUM_PARENT_DEPTH:
                    raise ValueError(
                        "Maximum Keramics VFS location layer depth exceeded."
                    )
                chain.append(current)
                current = getattr(current, "parent", None)
            layers = []
            previous_string = ""
            for node in reversed(chain):
                node_string = node.to_string()
                own_string = node_string[len(previous_string) :]
                label, _, _ = own_string.partition(": ")
                path_string = node.path.to_string()
                layers.append([label, path_string])
                previous_string = node_string
            return {"__type__": "KeramicsVfsLocation", "layers": layers}

        return value

    # Note: that the following functions do not follow the style guide
    # because they are part of the json.JSONEncoder object interface.
    # pylint: disable=invalid-name,method-hidden

    def default(self, path_spec_object):  # pylint: disable=arguments-renamed
        """Converts a path specification object into a JSON dictionary.

        The resulting dictionary of the JSON serialized objects consists of:
        {
            '__type__': 'PathSpec'
            'type_indicator': 'OS'
            'parent': { ... }
            ...
        }

        Here '__type__' indicates the object base type in this case this should
        be 'PathSpec'. The rest of the elements of the dictionary make up the
        path specification object properties. The supported property names are
        defined in path_spec_factory.Factory.PROPERTY_NAMES. Note that this method
        is called recursively for every path specification object and creates
        a dict of dicts in the process that is transformed into a JSON string
        by the JSON encoder.

        Args:
          path_spec_object (PathSpec): a path specification.

        Returns:
          dict[str, object]: JSON serialized objects.

        Raises:
          TypeError: if not an instance of PathSpec.
          ValueError: if the path specification contains a circular parent
              reference.
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError

        chain = []
        visited = set()
        current = path_spec_object
        while current is not None:
            if not isinstance(current, path_spec.PathSpec):
                raise TypeError
            node_identifier = id(current)
            if node_identifier in visited:
                raise ValueError("Circular path specification parent reference.")
            visited.add(node_identifier)
            chain.append(current)
            current = current.parent if current.HasParent() else None

        parent_dict = None
        for node in reversed(chain):
            json_dict = {"__type__": "PathSpec"}
            for property_name in path_spec_factory.Factory.PROPERTY_NAMES:
                property_value = getattr(node, property_name, None)
                if property_value is not None:
                    # Convert row_condition tuple to a list.
                    if property_name == "row_condition":
                        json_dict[property_name] = [
                            self._EncodeValue(value) for value in property_value
                        ]
                    elif property_name == "lower_path_specs":
                        if property_value:
                            json_dict[property_name] = [
                                self.default(layer_path_spec)
                                for layer_path_spec in property_value
                            ]
                    elif property_name == "upper_path_spec":
                        json_dict[property_name] = self.default(property_value)
                    else:
                        json_dict[property_name] = self._EncodeValue(property_value)

            if parent_dict is not None:
                json_dict["parent"] = parent_dict

            json_dict["type_indicator"] = node.type_indicator
            parent_dict = json_dict

        return parent_dict


class JsonPathSpecSerializer(serializer.PathSpecSerializer):
    """JSON path specification serializer object."""

    _MAXIMUM_PARENT_DEPTH = _MAXIMUM_PARENT_DEPTH

    @classmethod
    def _CheckParentDepth(cls, path_spec_object, depth=0, active_ancestors=None):
        """Verifies that a path specification parent chain is within bounds.

        Args:
          path_spec_object (PathSpec): a path specification.
          depth (Optional[int]): current nesting depth.
          active_ancestors (Optional[set[int]]): active ancestor object ids
              for cycle detection.

        Raises:
          ValueError: if the parent nesting depth exceeds _MAXIMUM_PARENT_DEPTH
              or contains a circular reference.
        """
        if active_ancestors is None:
            active_ancestors = set()

        chain = []
        current = path_spec_object
        current_depth = depth
        try:
            while current is not None:
                node_identifier = id(current)
                if node_identifier in active_ancestors:
                    raise ValueError("Circular path specification parent reference.")
                active_ancestors.add(node_identifier)
                chain.append(node_identifier)
                current_depth += 1
                if current_depth > cls._MAXIMUM_PARENT_DEPTH:
                    raise ValueError(
                        "Maximum path specification nesting depth exceeded."
                    )

                upper_path_spec = getattr(current, "upper_path_spec", None)
                if upper_path_spec is not None:
                    cls._CheckParentDepth(
                        upper_path_spec,
                        depth=current_depth,
                        active_ancestors=active_ancestors,
                    )

                lower_path_specs = getattr(current, "lower_path_specs", None)
                if lower_path_specs:
                    for layer_path_spec in lower_path_specs:
                        cls._CheckParentDepth(
                            layer_path_spec,
                            depth=current_depth,
                            active_ancestors=active_ancestors,
                        )

                current = getattr(current, "parent", None)
        finally:
            for node_identifier in chain:
                active_ancestors.discard(node_identifier)

    @classmethod
    def ReadSerialized(
        cls, json_string
    ):  # pylint: disable=arguments-differ,arguments-renamed
        """Reads a path specification from serialized form.

        Args:
          json_string (str): JSON serialized path specification.

        Returns:
          PathSpec: a path specification.

        Raises:
          TypeError: if the serialized JSON does not represent a PathSpec.
          ValueError: if the JSON nesting depth exceeds the maximum allowed.
        """
        json_decoder = _PathSpecJsonDecoder()
        try:
            path_spec_object = json_decoder.decode(json_string)
        except RecursionError as exception:
            raise ValueError(
                "Maximum path specification nesting depth exceeded."
            ) from exception

        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Serialized object is not a path specification.")

        cls._CheckParentDepth(path_spec_object)
        return path_spec_object

    @classmethod
    def WriteSerialized(
        cls, path_spec_object
    ):  # pylint: disable=arguments-differ,arguments-renamed
        """Writes a path specification to serialized form.

        Args:
          path_spec_object (PathSpec): a path specification.

        Returns:
          str: JSON serialized path specification.

        Raises:
          TypeError: if the object is not a PathSpec.
          ValueError: if the path specification nesting depth exceeds the
              maximum allowed.
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Unsupported path specification type.")

        cls._CheckParentDepth(path_spec_object)

        try:
            return json.dumps(path_spec_object, cls=_PathSpecJsonEncoder)
        except RecursionError as exception:
            raise ValueError(
                "Maximum path specification nesting depth exceeded."
            ) from exception
