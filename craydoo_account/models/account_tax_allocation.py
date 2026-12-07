from odoo import fields, models


class AccountTaxAllocation(models.AbstractModel):
    _name = "cd.account.tax.allocation"
    _description = "Tax Allocation"

    invoice_line_ids = fields.One2many(
        "cd.account.tax.allocation.line", "invoice_tax_id"
    )
    refund_line_ids = fields.One2many("cd.account.tax.allocation.line", "refund_tax_id")


class AccountTaxAllocationLine(models.Model):
    _name = "cd.account.tax.allocation.line"
    _description = "Tax Allocation Line"
    _order = "sequence, id"

    invoice_tax_id = fields.Many2one("cd.account.tax", ondelete="cascade")
    refund_tax_id = fields.Many2one("cd.account.tax", ondelete="cascade")
    sequence = fields.Integer(default=10)
    account_id = fields.Many2one("cd.account.account")
    tag_ids = fields.Many2many("cd.account.tax.tag", string="Tax Tags")
    percentage = fields.Float(required=True, default=100.0)
