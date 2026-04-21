Custom error handling
=====================

By default, `Schema.load <marshmallow.Schema.load>` will raise a :exc:`ValidationError <marshmallow.exceptions.ValidationError>` if passed invalid data.

You can specify a custom error-handling function for a :class:`Schema` by overriding the `handle_error <marshmallow.Schema.handle_error>`  method. The method receives the :exc:`ValidationError <marshmallow.exceptions.ValidationError>` and the original input data to be deserialized.

.. code-block:: python

    import logging
    from marshmallow import Schema, fields


    class AppError(Exception):
        pass


    class UserSchema(Schema):
        email = fields.Email()

        def handle_error(self, exc, data, **kwargs):
            """Log and raise our custom exception when (de)serialization fails."""
            logging.error(exc.messages)
            raise AppError("An error occurred with input: {0}".format(data))


    schema = UserSchema()
    schema.load({"email": "invalid-email"})  # raises AppError


.. _readable-error-messages:

Readable nested error messages
==============================

When validating nested schemas or lists of nested schemas, the :attr:`ValidationError.messages <marshmallow.exceptions.ValidationError.messages>`
attribute returns a nested dictionary structure. While this is useful for programmatic access, it can be hard to read
when you just want to quickly see **which field** failed validation, **at which level**, and **for what reason**.

The :exc:`ValidationError <marshmallow.exceptions.ValidationError>` class automatically formats nested errors
into human-readable strings when you print the exception or convert it to a string. No extra method calls needed.

Basic example
^^^^^^^^^^^^^

.. code-block:: python

    from marshmallow import Schema, fields, validate, ValidationError


    class AddressSchema(Schema):
        street = fields.String(required=True)
        zipcode = fields.String(
            validate=validate.Length(equal=5, error="Zipcode must be 5 characters")
        )


    class PersonSchema(Schema):
        name = fields.String(required=True)
        age = fields.Integer(required=True)
        address = fields.Nested(AddressSchema, required=True)


    schema = PersonSchema()
    try:
        schema.load({
            "name": "John",
            "age": "not-a-number",  # Invalid: should be integer
            "address": {
                "street": "123 Main St",
                "zipcode": "1234"  # Invalid: must be 5 characters
            }
        })
    except ValidationError as e:
        # Nested dictionary format (for programmatic access)
        print("Nested format (e.messages):")
        print(e.messages)
        # {
        #     'age': ['Not a valid integer.'],
        #     'address': {'zipcode': ['Zipcode must be 5 characters']}
        # }

        # Readable string format (just print the exception!)
        print("\nReadable format (print(e) or str(e)):")
        print(e)
        # age: Not a valid integer.
        # address.zipcode: Zipcode must be 5 characters.

With the readable format:

- ``age: Not a valid integer.`` clearly indicates the top-level ``age`` field failed
- ``address.zipcode: Zipcode must be 5 characters.`` clearly indicates the nested ``zipcode`` field within ``address`` failed


Lists of nested schemas
^^^^^^^^^^^^^^^^^^^^^^^^

For ``List`` fields containing nested schemas, indices are included in the path using bracket notation:

.. code-block:: python

    class ItemSchema(Schema):
        name = fields.String(required=True)
        price = fields.Float(required=True)


    class OrderSchema(Schema):
        items = fields.List(fields.Nested(ItemSchema))


    schema = OrderSchema()
    try:
        schema.load({
            "items": [
                {"name": "Apple", "price": 1.99},       # Valid
                {"name": "Banana", "price": "invalid"},  # Invalid: price not a number
                {"price": 0.99},                         # Invalid: name is missing
            ]
        })
    except ValidationError as e:
        print(e)
        # items[1].price: Not a valid number.
        # items[2].name: Missing data for required field.

The paths clearly indicate:

- ``items[1].price: Not a valid number.``: The ``price`` field of the **second item** (index 1) failed
- ``items[2].name: Missing data for required field.``: The ``name`` field of the **third item** (index 2) failed


Deeply nested structures
^^^^^^^^^^^^^^^^^^^^^^^^^

The string formatting handles arbitrarily deep nesting:

.. code-block:: python

    class ContactSchema(Schema):
        email = fields.Email()
        phone = fields.String()


    class ProfileSchema(Schema):
        contact = fields.Nested(ContactSchema)
        bio = fields.String()


    class UserSchema(Schema):
        profile = fields.Nested(ProfileSchema)


    schema = UserSchema()
    try:
        schema.load({
            "profile": {
                "contact": {
                    "email": "not-an-email",  # Invalid
                    "phone": "123-456-7890"
                }
            }
        })
    except ValidationError as e:
        print(e)
        # profile.contact.email: Not a valid email address.


Backward compatibility
^^^^^^^^^^^^^^^^^^^^^^

The :attr:`ValidationError.messages <marshmallow.exceptions.ValidationError.messages>` attribute still returns
the original nested dictionary structure for backward compatibility. This means:

1. **Existing code that accesses** ``e.messages`` **continues to work unchanged**
2. **Printing or converting to string** (``str(e)``, ``print(e)``) now shows the readable format

.. code-block:: python

    try:
        schema.load(invalid_data)
    except ValidationError as e:
        # Programmatic access: still works as before
        if "age" in e.messages:
            handle_age_error(e.messages["age"])

        # Human-readable output: now shows paths
        print(f"Validation failed:\n{e}")


Comparison table
^^^^^^^^^^^^^^^^

+-----------------------------------+-------------------------------------------+
| Nested format (``e.messages``)    | Readable format (``print(e)`` or ``str(e)``) |
+===================================+===========================================+
| .. code-block:: python            | .. code-block:: text                     |
|                                   |                                           |
|    {                              |    age: Not a valid integer.             |
|        'age': ['Not a valid...'],|    address.zipcode: Invalid value.       |
|        'address': {              |    user.addresses[0].street: Required.   |
|            'zipcode': [...]      |                                           |
|        },                         |                                           |
|        'user': {                  |                                           |
|            'addresses': {         |                                           |
|                0: {'street': ...}|                                           |
|            }                      |                                           |
|        }                          |                                           |
|    }                              |                                           |
+-----------------------------------+-------------------------------------------+

The readable format makes it much easier to:

1. **Quickly debug** by showing exactly which field failed at a glance
2. **Log errors** with full context without manual traversal
3. **Display user-friendly messages** in APIs or web forms
