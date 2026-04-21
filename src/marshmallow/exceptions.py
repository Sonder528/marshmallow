"""Exception classes for marshmallow-related errors."""

from __future__ import annotations

import typing

# Key used for schema-level validation errors
SCHEMA = "_schema"


class MarshmallowError(Exception):
    """Base class for all marshmallow-related errors."""


def _get_field_path(
    parent_path: str,
    key: str | int,
    *,
    separator: str = ".",
    index_format: str = "[{index}]",
) -> str:
    """Construct a field path from parent path and a key.

    :param parent_path: The parent path (e.g., 'user', 'addresses[0]')
    :param key: The current key (string for field names, int for list indices)
    :param separator: The separator to use between field names
    :param index_format: The format string for list indices
    :return: The constructed path (e.g., 'user.name', 'addresses[0].city')
    """
    if isinstance(key, int):
        index_str = index_format.format(index=key)
        return f"{parent_path}{index_str}"
    if parent_path:
        return f"{parent_path}{separator}{key}"
    return str(key)


def _flatten_errors(
    errors: typing.Any,
    parent_path: str = "",
    *,
    separator: str = ".",
    index_format: str = "[{index}]",
) -> dict[str, list[str]]:
    """Recursively flatten nested error messages into a dictionary with dot-notation paths.

    :param errors: The nested error structure (dict, list, or string)
    :param parent_path: The parent path to prepend to keys
    :param separator: The separator to use between field names
    :param index_format: The format string for list indices
    :return: A dictionary with flattened paths as keys and error lists as values
    """
    result: dict[str, list[str]] = {}

    def get_path(key: str | int) -> str:
        return _get_field_path(
            parent_path, key, separator=separator, index_format=index_format
        )

    if isinstance(errors, dict):
        for key, value in errors.items():
            current_path = get_path(key)
            if isinstance(value, dict):
                nested = _flatten_errors(
                    value, current_path, separator=separator, index_format=index_format
                )
                result.update(nested)
            elif isinstance(value, list):
                all_strings = all(isinstance(v, (str, bytes)) for v in value)
                if all_strings:
                    result[current_path] = [str(v) if isinstance(v, bytes) else v for v in value]
                else:
                    nested = _flatten_errors(
                        value, current_path, separator=separator, index_format=index_format
                    )
                    result.update(nested)
            elif isinstance(value, (str, bytes)):
                result[current_path] = [str(value) if isinstance(value, bytes) else value]
    elif isinstance(errors, list):
        for idx, value in enumerate(errors):
            current_path = get_path(idx)
            if isinstance(value, dict):
                nested = _flatten_errors(
                    value, current_path, separator=separator, index_format=index_format
                )
                result.update(nested)
            elif isinstance(value, list):
                nested = _flatten_errors(
                    value, current_path, separator=separator, index_format=index_format
                )
                result.update(nested)
            elif isinstance(value, (str, bytes)):
                result[current_path] = [str(value) if isinstance(value, bytes) else value]

    return result


class ValidationError(MarshmallowError):
    """Raised when validation fails on a field or schema.

    Validators and custom fields should raise this exception.

    :param message: An error message, list of error messages, or dict of
        error messages. If a dict, the keys are subitems and the values are error messages.
    :param field_name: Field name to store the error on.
    :param data: Raw input data.
    :param valid_data: Valid (de)serialized data.
    """

    def __init__(
        self,
        message: str | list | dict,
        field_name: str = SCHEMA,
        data: typing.Mapping[str, typing.Any]
        | typing.Iterable[typing.Mapping[str, typing.Any]]
        | None = None,
        valid_data: list[typing.Any] | dict[str, typing.Any] | None = None,
        **kwargs,
    ):
        self.messages = [message] if isinstance(message, (str, bytes)) else message
        self.field_name = field_name
        self.data = data
        self.valid_data = valid_data
        self.kwargs = kwargs
        super().__init__(message)

    def normalized_messages(self):
        if self.field_name == SCHEMA and isinstance(self.messages, dict):
            return self.messages
        return {self.field_name: self.messages}

    @property
    def messages_dict(self) -> dict[str, typing.Any]:
        if not isinstance(self.messages, dict):
            raise TypeError(
                "cannot access 'messages_dict' when 'messages' is of type "
                + type(self.messages).__name__
            )
        return self.messages

    def messages_with_path(
        self,
        *,
        separator: str = ".",
        index_format: str = "[{index}]",
    ) -> dict[str, list[str]]:
        """Return flattened error messages with dot-notation field paths.

        This method converts nested error dictionaries into a flat structure
        where keys are dot-notation paths indicating exactly where each error
        occurred in the nested data structure.

        :param separator: The separator to use between field names (default: '.')
        :param index_format: The format string for list indices (default: '[{index}]')
        :return: A dictionary with field paths as keys and lists of error messages as values

        Example:
            >>> from marshmallow import Schema, fields, ValidationError
            >>>
            >>> class AddressSchema(Schema):
            ...     street = fields.String(required=True)
            ...     zipcode = fields.String(validate=lambda x: len(x) == 5)
            >>>
            >>> class PersonSchema(Schema):
            ...     name = fields.String(required=True)
            ...     age = fields.Integer(required=True)
            ...     address = fields.Nested(AddressSchema, required=True)
            >>>
            >>> schema = PersonSchema()
            >>> try:
            ...     schema.load({
            ...         'name': 'John',
            ...         'age': 'invalid',
            ...         'address': {'street': '123 Main St', 'zipcode': '123'}
            ...     })
            ... except ValidationError as e:
            ...     print(e.messages_with_path())
            {
                'age': ['Not a valid integer.'],
                'address.zipcode': ['Invalid value.']
            }

        For lists of nested schemas:
            >>> from marshmallow import Schema, fields, ValidationError
            >>>
            >>> class ItemSchema(Schema):
            ...     name = fields.String(required=True)
            ...     price = fields.Float(required=True)
            >>>
            >>> class OrderSchema(Schema):
            ...     items = fields.List(fields.Nested(ItemSchema))
            >>>
            >>> schema = OrderSchema()
            >>> try:
            ...     schema.load({
            ...         'items': [
            ...             {'name': 'Apple', 'price': 1.99},
            ...             {'name': 'Banana', 'price': 'invalid'},
            ...             {'price': 0.99}
            ...         ]
            ...     })
            ... except ValidationError as e:
            ...     print(e.messages_with_path())
            {
                'items[1].price': ['Not a valid number.'],
                'items[2].name': ['Missing data for required field.']
            }
        """
        normalized = self.normalized_messages()
        return _flatten_errors(
            normalized, "", separator=separator, index_format=index_format
        )


class RegistryError(NameError):
    """Raised when an invalid operation is performed on the serializer
    class registry.
    """


class StringNotCollectionError(MarshmallowError, TypeError):
    """Raised when a string is passed when a list of strings is expected."""


class _FieldInstanceResolutionError(MarshmallowError, TypeError):
    """Raised when an argument is passed to a field class that cannot be resolved to a Field instance."""
