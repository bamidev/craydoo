"""Email addresses attached to a `cd.contact.info`.

TODO: improve this docstring.
"""

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.mail import email_normalize


class ContactEmail(models.Model):
    """One email address belonging to a `cd.contact.info`.

    TODO: improve this docstring.
    """

    _name = "cd.contact.email"
    _description = "Email Address"
    _inherit = ["cd.contact.primaries_mixin"]
    _rec_name = "address"
    _order = "is_primary desc, id"

    contact_info_id = fields.Many2one(
        "cd.contact.info", required=True, ondelete="cascade"
    )
    address = fields.Char(required=True)

    @api.constrains("address")
    def _check_address(self):
        for email in self:
            if email.address and not email_normalize(email.address):
                raise ValidationError(
                    self.env._("%s is not a valid email address.", email.address)
                )
