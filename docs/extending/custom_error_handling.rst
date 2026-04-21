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


.. _flattened-error-paths:

Flattened error paths with ``messages_with_path()``
----------------------------------------------------

When validating nested schemas or lists of nested schemas, the default :attr:`ValidationError.messages <marshmallow.exceptions.ValidationError.messages>`
attribute returns a nested dictionary structure. This can be difficult to work with when you need to quickly identify
**which field** failed validation, **at which level** in the nested structure, and **for what reason**.

The :meth:`ValidationError.messages_with_path() <marshmallow.exceptions.ValidationError.messages_with_path>` method
converts these nested error dictionaries into a flat structure where keys are **dot-notation paths** indicating
exactly where each error occurred.

Basic example
^^^^^^^^^^^^^

.. code-block:: python

    from marshmallow import Schema, fields, ValidationError


    class AddressSchema(Schema):
        street = fields.String(required=True)
        zipcode = fields.String(validate=lambda x: len(x) == 5)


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
        # Nested format (original)
        print("Nested format:")
        print(e.messages)
        # {
        #     'age': ['Not a valid integer.'],
        #     'address': {'zipcode': ['Invalid value.']}
        # }

        # Flattened format with paths (new!)
        print("\nFlattened format with paths:")
        print(e.messages_with_path())
        # {
        #     'age': ['Not a valid integer.'],
        #     'address.zipcode': ['Invalid value.']
        # }

With this flattened format:

- ``'age'`` clearly indicates the top-level ``age`` field failed
- ``'address.zipcode'`` clearly indicates the nested ``zipcode`` field within ``address`` failed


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
        print(e.messages_with_path())
        # {
        #     'items[1].price': ['Not a valid number.'],
        #     'items[2].name': ['Missing data for required field.']
        # }

The paths clearly indicate:

- ``'items[1].price'``: The ``price`` field of the **second item** (index 1) failed
- ``'items[2].name'``: The ``name`` field of the **third item** (index 2) failed


Deeply nested structures
^^^^^^^^^^^^^^^^^^^^^^^^^

The method handles arbitrarily deep nesting:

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
        print(e.messages_with_path())
        # {
        #     'profile.contact.email': ['Not a valid email address.']
        # }


Customizing the path format
^^^^^^^^^^^^^^^^^^^^^^^^^^^

You can customize the separator and index format using the ``separator`` and ``index_format`` parameters:

.. code-block:: python

    # Use slash as separator and dot for indices (JSONPath style)
    errors = e.messages_with_path(separator="/", index_format="[{index}]")
    # {'items/[0]/price': ['Not a valid number.']}

    # Use double underscore as separator (some frameworks use this)
    errors = e.messages_with_path(separator="__")
    # {'address__zipcode': ['Invalid value.']}

    # Use dot notation for indices (JavaScript style)
    errors = e.messages_with_path(index_format=".{index}")
    # {'items.0.price': ['Not a valid number.']}


Comparison: nested vs. flattened
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

+-------------------------------+---------------------------------------+
| Nested format (``messages``)  | Flattened format (``messages_with_path()``) |
+===============================+=======================================+
| .. code-block:: python        | .. code-block:: python               |
|                               |                                       |
|    {                          |    {                                  |
|        'user': {              |        'user.name': ['Required'],   |
|            'name': [...],     |        'user.email': ['Invalid'],   |
|            'email': [...],    |        'user.addresses[0].zip':     |
|            'addresses': {     |            ['Invalid zip'],          |
|                0: {           |        'user.addresses[1].street':  |
|                    'zip': [...]|           ['Required']              |
|                },              |    }                                  |
|                1: {           |                                       |
|                    'street': [...]                                       |
|                }              |                                       |
|            }                  |                                       |
|        }                      |                                       |
|    }                          |                                       |
+-------------------------------+---------------------------------------+

The flattened format makes it much easier to:

1. **Quickly locate** which field failed at a glance
2. **Iterate** over all errors uniformly
3. **Display** user-friendly error messages showing the full path
4. **Map** errors to form fields in web applications
