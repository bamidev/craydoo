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
    _inherits = {"cd.contact.partner": "partner_id"}
    _order = "name"

    partner_id = fields.Many2one(
        "cd.contact.partner", required=True, ondelete="cascade", copy=False
    )
    name = fields.Char(required=True)
    vat_id = fields.Char(string="Tax ID")
