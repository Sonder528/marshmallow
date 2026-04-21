"""Exception classes for marshmallow-related errors."""

from __future__ import annotations

import typing

# Key used for schema-level validation errors
SCHEMA = "_schema"


class MarshmallowError(Exception):
    """Base class for all marshmallow-related errors."""


def _format_error_messages(
    errors: typing.Any,
    parent_path: str = "",
) -> list[str]:
    """Recursively format nested error messages into a list of human-readable strings.

    Each string includes the full field path and the error message, making it easy
    to see exactly which field failed validation at a glance.

    :param errors: The nested error structure (dict, list, or string)
    :param parent_path: The parent path to prepend to keys
    :return: A list of formatted error strings
    """
    result: list[str] = []

    def get_path(key: str | int) -> str:
        if isinstance(key, int):
            return f"{parent_path}[{key}]"
        if parent_path:
            return f"{parent_path}.{key}"
        return str(key)

    if isinstance(errors, dict):
        for key, value in errors.items():
            current_path = get_path(key)
            if isinstance(value, dict):
                nested = _format_error_messages(value, current_path)
                result.extend(nested)
            elif isinstance(value, list):
                all_strings = all(isinstance(v, (str, bytes)) for v in value)
                if all_strings:
                    for msg in value:
                        msg_str = str(msg, "utf-8") if isinstance(msg, bytes) else str(msg)
                        result.append(f"{current_path}: {msg_str}")
                else:
                    nested = _format_error_messages(value, current_path)
                    result.extend(nested)
            elif isinstance(value, (str, bytes)):
                msg_str = str(value, "utf-8") if isinstance(value, bytes) else str(value)
                result.append(f"{current_path}: {msg_str}")
    elif isinstance(errors, list):
        for idx, value in enumerate(errors):
            current_path = get_path(idx)
            if isinstance(value, dict):
                nested = _format_error_messages(value, current_path)
                result.extend(nested)
            elif isinstance(value, list):
                nested = _format_error_messages(value, current_path)
                result.extend(nested)
            elif isinstance(value, (str, bytes)):
                msg_str = str(value, "utf-8") if isinstance(value, bytes) else str(value)
                result.append(f"{current_path}: {msg_str}")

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

    def __str__(self) -> str:
        """Return a human-readable string representation of the validation errors.

        For nested schemas and lists of nested schemas (when ``messages`` is a dict),
        this method formats errors with full field paths so you can immediately see
        which field failed validation, at which level, and for what reason.

        For simple string or list messages, the original behavior is preserved for
        backward compatibility.

        Example (nested schema):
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
            ...         'age': 'not-a-number',
            ...         'address': {
            ...             'street': '123 Main St',
            ...             'zipcode': '1234'
            ...         }
            ...     })
            ... except ValidationError as e:
            ...     print(str(e))
            age: Not a valid integer.
            address.zipcode: Invalid value.

        Example (list of nested schemas):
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
            ...     print(str(e))
            items[1].price: Not a valid number.
            items[2].name: Missing data for required field.
        """
        if isinstance(self.messages, dict):
            normalized = self.normalized_messages()
            formatted = _format_error_messages(normalized, "")
            return "\n".join(formatted)
        return super().__str__()


class RegistryError(NameError):
    """Raised when an invalid operation is performed on the serializer
    class registry.
    """


class StringNotCollectionError(MarshmallowError, TypeError):
    """Raised when a string is passed when a list of strings is expected."""


class _FieldInstanceResolutionError(MarshmallowError, TypeError):
    """Raised when an argument is passed to a field class that cannot be resolved to a Field instance."""
