import pytest

from marshmallow import Schema, fields
from marshmallow.exceptions import SCHEMA, ValidationError


class TestValidationError:
    def test_stores_message_in_list(self):
        err = ValidationError("foo")
        assert err.messages == ["foo"]

    def test_can_pass_list_of_messages(self):
        err = ValidationError(["foo", "bar"])
        assert err.messages == ["foo", "bar"]

    def test_stores_dictionaries(self):
        messages = {"user": {"email": ["email is invalid"]}}
        err = ValidationError(messages)
        assert err.messages == messages

    def test_can_store_field_name(self):
        err = ValidationError("invalid email", field_name="email")
        assert err.field_name == "email"

    def test_str(self):
        err = ValidationError("invalid email")
        assert str(err) == "invalid email"

        err2 = ValidationError("invalid email", "email")
        assert str(err2) == "invalid email"

    def test_stores_dictionaries_in_messages_dict(self):
        messages = {"user": {"email": ["email is invalid"]}}
        err = ValidationError(messages)
        assert err.messages_dict == messages

    def test_messages_dict_type_error_on_badval(self):
        err = ValidationError("foo")
        with pytest.raises(TypeError) as excinfo:
            err.messages_dict  # noqa: B018
        assert "cannot access 'messages_dict' when 'messages' is of type list" in str(
            excinfo.value
        )


class TestValidationErrorMessagesWithPath:
    def test_simple_flat_error(self):
        err = ValidationError("invalid email", field_name="email")
        result = err.messages_with_path()
        assert result == {"email": ["invalid email"]}

    def test_single_level_nested_error(self):
        messages = {"user": {"email": ["email is invalid"]}}
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {"user.email": ["email is invalid"]}

    def test_multi_level_nested_error(self):
        messages = {
            "user": {
                "profile": {
                    "contact": {
                        "email": ["invalid email format"],
                        "phone": ["invalid phone number"],
                    }
                }
            }
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "user.profile.contact.email": ["invalid email format"],
            "user.profile.contact.phone": ["invalid phone number"],
        }

    def test_multiple_errors_same_level(self):
        messages = {
            "name": ["name is required"],
            "age": ["age must be a number"],
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "name": ["name is required"],
            "age": ["age must be a number"],
        }

    def test_list_index_errors(self):
        messages = {
            "items": {
                0: {"name": ["name is required"]},
                1: {"price": ["price must be positive"]},
            }
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "items[0].name": ["name is required"],
            "items[1].price": ["price must be positive"],
        }

    def test_nested_list_errors(self):
        messages = {
            "orders": {
                0: {
                    "items": {
                        0: {"sku": ["invalid sku"]},
                        1: {"quantity": ["quantity must be > 0"]},
                    }
                },
                1: {"customer_id": ["customer not found"]},
            }
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "orders[0].items[0].sku": ["invalid sku"],
            "orders[0].items[1].quantity": ["quantity must be > 0"],
            "orders[1].customer_id": ["customer not found"],
        }

    def test_mixed_nested_and_list_errors(self):
        messages = {
            "user": {
                "name": ["name is required"],
                "addresses": {
                    0: {"street": ["street is required"]},
                    1: {"zip": ["invalid zip code"]},
                },
            }
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "user.name": ["name is required"],
            "user.addresses[0].street": ["street is required"],
            "user.addresses[1].zip": ["invalid zip code"],
        }

    def test_custom_separator(self):
        messages = {"user": {"profile": {"email": ["invalid email"]}}}
        err = ValidationError(messages)
        result = err.messages_with_path(separator="->")
        assert result == {"user->profile->email": ["invalid email"]}

    def test_custom_index_format(self):
        messages = {"items": {0: {"name": ["required"]}, 1: {"price": ["invalid"]}}}
        err = ValidationError(messages)
        result = err.messages_with_path(index_format=".{index}")
        assert result == {
            "items.0.name": ["required"],
            "items.1.price": ["invalid"],
        }

    def test_custom_separator_and_index_format(self):
        messages = {
            "orders": {
                0: {
                    "items": {
                        0: {"sku": ["invalid"]},
                    }
                },
            }
        }
        err = ValidationError(messages)
        result = err.messages_with_path(separator="/", index_format="[{index}]")
        assert result == {"orders/[0]/items/[0]/sku": ["invalid"]}

    def test_schema_level_errors(self):
        messages = {SCHEMA: ["schema level error"]}
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {"_schema": ["schema level error"]}

    def test_schema_errors_with_field_errors(self):
        messages = {
            SCHEMA: ["invalid overall structure"],
            "name": ["name is required"],
            "user": {"email": ["invalid email"]},
        }
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "_schema": ["invalid overall structure"],
            "name": ["name is required"],
            "user.email": ["invalid email"],
        }

    def test_multiple_error_messages_same_field(self):
        messages = {"password": ["too short", "must contain number", "must contain uppercase"]}
        err = ValidationError(messages)
        result = err.messages_with_path()
        assert result == {
            "password": ["too short", "must contain number", "must contain uppercase"]
        }

    def test_empty_messages(self):
        err = ValidationError({})
        result = err.messages_with_path()
        assert result == {}

    def test_with_schema_load_real_scenario(self):
        class AddressSchema(Schema):
            street = fields.String(required=True)
            zipcode = fields.String(validate=lambda x: len(x) == 5)

        class PersonSchema(Schema):
            name = fields.String(required=True)
            age = fields.Integer(required=True)
            address = fields.Nested(AddressSchema, required=True)

        class CompanySchema(Schema):
            name = fields.String(required=True)
            ceo = fields.Nested(PersonSchema, required=True)
            employees = fields.List(fields.Nested(PersonSchema))

        schema = CompanySchema()
        with pytest.raises(ValidationError) as excinfo:
            schema.load({
                "name": "ACME",
                "ceo": {
                    "name": "John",
                    "age": "not-a-number",
                    "address": {
                        "street": "123 Main St",
                        "zipcode": "1234"
                    }
                },
                "employees": [
                    {"name": "Alice", "age": 25, "address": {"street": "456 Oak", "zipcode": "123"}},
                    {"name": "Bob", "age": "invalid", "address": {"street": "789 Pine", "zipcode": "12345"}},
                ]
            })

        errors_with_path = excinfo.value.messages_with_path()

        assert "ceo.age" in errors_with_path
        assert "ceo.address.zipcode" in errors_with_path
        assert "employees[0].address.zipcode" in errors_with_path
        assert "employees[1].age" in errors_with_path
