"""Companies, one of the contact kinds mixed into `cd.contact.info`.

TODO: improve this docstring.
"""

from odoo import fields, models


class ContactCompany(models.Model):
    """A company-type contact.

    TODO: improve this docstring.
    """

    _name = "cd.contact.company"
    _description = "Company"
    _inherit = ["cd.contact.mixin"]
    _order = "name"

    name = fields.Char(required=True)
    vat_id = fields.Char(string="Tax ID")
