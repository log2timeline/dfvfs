"""The JSON serializer object implementation."""

import base64
import binascii
import json

from dfvfs.lib import definitions
from dfvfs.path import factory as path_spec_factory
from dfvfs.path import path_spec
from dfvfs.serializer import serializer


class _PathSpecJsonDecoder(json.JSONDecoder):
    """Path specification JSON decoder."""

    _BYTES_PROPERTY_NAMES = frozenset(["initialization_vector", "key"])

    _CLASS_TYPES = frozenset(["PathSpec"])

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

        for property_name in self._STRING_PROPERTY_NAMES:
            if property_name in json_dict:
                property_value = json_dict[property_name]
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


class _PathSpecJsonEncoder(json.JSONEncoder):
    """Path specification object JSON encoder."""

    def _EncodeValue(self, value):
        """Encodes a property value into a JSON-serializable representation.

        Args:
          value (object): property value.

        Returns:
          object: JSON-serializable value.
        """
        if isinstance(value, bytes):
            encoded_value = base64.b64encode(value).decode("ascii")
            return {"__type__": "bytes", "value": encoded_value}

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
        """
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError

        json_dict = {"__type__": "PathSpec"}
        for property_name in path_spec_factory.Factory.PROPERTY_NAMES:
            property_value = getattr(path_spec_object, property_name, None)
            if property_value is not None:
                # Convert row_condition tuple to a list.
                if property_name == "row_condition":
                    json_dict[property_name] = [
                        self._EncodeValue(value) for value in property_value
                    ]
                else:
                    json_dict[property_name] = self._EncodeValue(property_value)

        if path_spec_object.HasParent():
            json_dict["parent"] = self.default(path_spec_object.parent)

        json_dict["type_indicator"] = path_spec_object.type_indicator

        return json_dict


class JsonPathSpecSerializer(serializer.PathSpecSerializer):
    """JSON path specification serializer object."""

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
        """
        json_decoder = _PathSpecJsonDecoder()
        path_spec_object = json_decoder.decode(json_string)
        if not isinstance(path_spec_object, path_spec.PathSpec):
            raise TypeError("Serialized object is not a path specification.")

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
        """
        return json.dumps(path_spec_object, cls=_PathSpecJsonEncoder)
