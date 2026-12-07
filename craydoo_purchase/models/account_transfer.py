from odoo import fields, models


class AccountTransfer(models.Model):
    _inherit = "cd.account.transfer"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])


class AccountTransferDraft(models.TransientModel):
    _inherit = "cd.account.transfer.draft"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])
