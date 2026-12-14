"""Tests for `cd.contact.person`.

TODO: improve this docstring.
"""

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestContactPerson(TransactionCase):
    """Tests for `cd.contact.person`.

    TODO: improve this docstring.
    """

    def test_create_flattens_into_contact_info(self):
        """Creating a person also creates its backing `cd.contact.info`
        with the same fields.
        """
        person = self.env["cd.contact.person"].create(
            {
                "name": "John Doe",
                "city": "Rotterdam",
            }
        )
        self.assertTrue(person.contact_info_id)
        self.assertEqual(person.contact_info_id.name, "John Doe")
        self.assertEqual(person.contact_info_id.city, "Rotterdam")

    def test_create_with_explicit_contact_info(self):
        """Creating a person with an explicit `contact_info_id` keeps
        that contact info instead of creating a new one.
        """
        info = self.env["cd.contact.info"].create({"name": "Existing Info"})
        person = self.env["cd.contact.person"].create({"contact_info_id": info.id})
        self.assertEqual(person.contact_info_id, info)
        self.assertEqual(person.name, "Existing Info")

    def test_editing_person_writes_through_to_contact_info(self):
        """Editing a person's field writes through to its backing
        `cd.contact.info`.
        """
        person = self.env["cd.contact.person"].create({"name": "Jane Roe"})
        person.city = "Eindhoven"
        self.assertEqual(person.contact_info_id.city, "Eindhoven")

    def test_function_is_specific_to_person(self):
        """`function` is a person-specific field, settable on creation."""
        person = self.env["cd.contact.person"].create(
            {
                "name": "Jane Roe",
                "function": "Engineer",
            }
        )
        self.assertEqual(person.function, "Engineer")

    def test_display_name_combines_salutation_first_infix_last(self):
        """`display_name` combines salutation, first name, infix, and
        last name, in that order.
        """
        person = self.env["cd.contact.person"].create(
            {
                "salutation": "mr",
                "first_name": "Jan",
                "infix": "van der",
                "name": "Berg",
            }
        )
        self.assertEqual(person.display_name, "Mr. Jan van der Berg")

    def test_display_name_without_infix(self):
        """`display_name` skips the infix when there isn't one."""
        person = self.env["cd.contact.person"].create(
            {"first_name": "Jane", "name": "Doe"}
        )
        self.assertEqual(person.display_name, "Jane Doe")

    def test_requires_first_or_last_name(self):
        """Creating a person without a first or last name raises."""
        with self.assertRaises(ValidationError):
            self.env["cd.contact.person"].create({})
