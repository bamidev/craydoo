"""Languages attached to a `cd.contact.info`.

TODO: improve this docstring.
"""

from odoo import fields, models


class ContactLanguage(models.Model):
    """One language belonging to a `cd.contact.info`.

    TODO: improve this docstring.
    """

    _name = "cd.contact.language"
    _description = "Language"
    _inherit = ["cd.contact.primaries_mixin"]
    _rec_name = "language_id"
    _order = "is_primary desc, id"

    contact_info_id = fields.Many2one(
        "cd.contact.info", required=True, ondelete="cascade"
    )
    language_id = fields.Many2one("res.lang", required=True)
