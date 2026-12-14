"""Tests for `cd.contact.company`.

TODO: improve this docstring.
"""

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestContactCompany(TransactionCase):
    """Tests for `cd.contact.company`.

    TODO: improve this docstring.
    """

    def test_create_flattens_into_contact_info(self):
        """Creating a company flattens its fields into `contact_info_id`.

        TODO: improve this docstring.
        """
        company = self.env["cd.contact.company"].create(
            {
                "name": "Acme Corp",
                "city": "Breda",
            }
        )
        self.assertTrue(company.contact_info_id)
        self.assertEqual(company.contact_info_id.name, "Acme Corp")

    def test_vat_id_is_specific_to_company(self):
        """`vat_id` is a company-specific field.

        TODO: improve this docstring.
        """
        company = self.env["cd.contact.company"].create(
            {
                "name": "Acme Corp",
                "vat_id": "NL123456789B01",
            }
        )
        self.assertEqual(company.vat_id, "NL123456789B01")
