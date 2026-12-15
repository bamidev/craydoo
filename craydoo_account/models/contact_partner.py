"""Contact partner extension: the receivable/payable accounts to post a
contact's invoices to.

TODO: improve this docstring.
"""

from odoo import fields, models


class ContactPartner(models.Model):
    """Adds `receivable_account_id`/`payable_account_id` to
    `cd.contact.partner`, so every `cd.contact.person`/`cd.contact.company`
    (both `_inherits` it) has them too.
    """

    _inherit = "cd.contact.partner"

    receivable_account_id = fields.Many2one("cd.account.account")
    payable_account_id = fields.Many2one("cd.account.account")
