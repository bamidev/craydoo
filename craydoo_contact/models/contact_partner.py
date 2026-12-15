"""The shared "billable entity" both contact kinds are.

TODO: improve this docstring.
"""

from odoo import api, fields, models


class ContactPartner(models.Model):
    """`cd.contact.person` and `cd.contact.company` both `_inherits` this,
    so every field added here (e.g. by `craydoo_account`) is automatically
    available on both, regardless of which kind of contact it is.
    """

    _name = "cd.contact.partner"
    _description = "Partner"

    person_ids = fields.One2many("cd.contact.person", "partner_id")
    company_ids = fields.One2many("cd.contact.company", "partner_id")
    contact_info_id = fields.Many2one(
        "cd.contact.info", compute="_compute_contact_info_id"
    )

    @api.depends("person_ids.contact_info_id", "company_ids.contact_info_id")
    def _compute_contact_info_id(self):
        for partner in self:
            partner.contact_info_id = (
                partner.person_ids.contact_info_id
                or partner.company_ids.contact_info_id
            )
