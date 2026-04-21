import pytest

from marshmallow import Schema, fields, validate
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

    def test_str_simple_message(self):
        err = ValidationError("invalid email")
        assert str(err) == "invalid email"

        err2 = ValidationError("invalid email", "email")
        assert str(err2) == "invalid email"

    def test_str_list_message(self):
        err = ValidationError(["error1", "error2"])
        assert str(err) == "['error1', 'error2']"

    def test_str_nested_dict_message(self):
        messages = {"user": {"email": ["email is invalid"]}}
        err = ValidationError(messages)
        assert str(err) == "user.email: email is invalid"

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


class TestValidationErrorNestedErrors:
    def test_single_level_nested_error_str(self):
        messages = {"user": {"email": ["email is invalid"]}}
        err = ValidationError(messages)
        assert str(err) == "user.email: email is invalid"

    def test_multi_level_nested_error_str(self):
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
        result = str(err)
        assert "user.profile.contact.email: invalid email format" in result
        assert "user.profile.contact.phone: invalid phone number" in result

    def test_multiple_errors_same_level_str(self):
        messages = {
            "name": ["name is required"],
            "age": ["age must be a number"],
        }
        err = ValidationError(messages)
        result = str(err)
        assert "name: name is required" in result
        assert "age: age must be a number" in result

    def test_list_index_errors_str(self):
        messages = {
            "items": {
                0: {"name": ["name is required"]},
                1: {"price": ["price must be positive"]},
            }
        }
        err = ValidationError(messages)
        result = str(err)
        assert "items[0].name: name is required" in result
        assert "items[1].price: price must be positive" in result

    def test_nested_list_errors_str(self):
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
        result = str(err)
        assert "orders[0].items[0].sku: invalid sku" in result
        assert "orders[0].items[1].quantity: quantity must be > 0" in result
        assert "orders[1].customer_id: customer not found" in result

    def test_mixed_nested_and_list_errors_str(self):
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
        result = str(err)
        assert "user.name: name is required" in result
        assert "user.addresses[0].street: street is required" in result
        assert "user.addresses[1].zip: invalid zip code" in result

    def test_schema_level_errors_str(self):
        messages = {SCHEMA: ["schema level error"]}
        err = ValidationError(messages)
        assert str(err) == "_schema: schema level error"

    def test_schema_errors_with_field_errors_str(self):
        messages = {
            SCHEMA: ["invalid overall structure"],
            "name": ["name is required"],
            "user": {"email": ["invalid email"]},
        }
        err = ValidationError(messages)
        result = str(err)
        assert "_schema: invalid overall structure" in result
        assert "name: name is required" in result
        assert "user.email: invalid email" in result

    def test_multiple_error_messages_same_field_str(self):
        messages = {"password": ["too short", "must contain number", "must contain uppercase"]}
        err = ValidationError(messages)
        result = str(err)
        assert "password: too short" in result
        assert "password: must contain number" in result
        assert "password: must contain uppercase" in result

    def test_empty_messages_str(self):
        err = ValidationError({})
        assert str(err) == ""

    def test_with_schema_load_real_scenario(self):
        class AddressSchema(Schema):
            street = fields.String(required=True)
            zipcode = fields.String(
                validate=validate.Length(equal=5, error="Zipcode must be 5 characters")
            )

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

        error_str = str(excinfo.value)

        assert "ceo.age" in error_str
        assert "ceo.address.zipcode" in error_str
        assert "employees[0].address.zipcode" in error_str
        assert "employees[1].age" in error_str

    def test_messages_unchanged_for_backward_compatibility(self):
        messages = {
            "user": {
                "profile": {
                    "email": ["invalid email"]
                }
            }
        }
        err = ValidationError(messages)

        assert err.messages == messages
        assert err.normalized_messages() == messages
        assert err.messages_dict == messages
