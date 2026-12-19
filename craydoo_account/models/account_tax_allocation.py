"""Allocation of a tax's amount across destination accounts.

TODO: improve this docstring.
"""

from odoo import fields, models
from odoo.exceptions import UserError


class AccountTaxAllocation(models.AbstractModel):
    """Mixin providing `invoice_line_ids`/`refund_line_ids` to a tax model.

    TODO: improve this docstring.
    """

    _name = "cd.account.tax.allocation"
    _description = "Tax Allocation"

    invoice_line_ids = fields.One2many(
        "cd.account.tax.allocation.line", "invoice_tax_id"
    )
    refund_line_ids = fields.One2many("cd.account.tax.allocation.line", "refund_tax_id")

    def _split_amount(self, amount):
        """`(allocation, portion)` pairs splitting `amount` (minor currency
        units) across `self.invoice_line_ids` by `percentage` - the last
        allocation line absorbs the rounding, so the portions always sum
        to exactly `amount`. Raises if any allocation lacks a destination
        account; returns `[]` if there are no allocations at all, leaving
        it to the caller to raise its own contextually-worded error for
        that case.
        """
        self.ensure_one()
        allocated = 0
        portions = []
        allocations = self.invoice_line_ids
        for i, allocation in enumerate(allocations):
            if not allocation.account_id:
                raise UserError(
                    self.env._(
                        "One of %(tax)s's allocations has no destination account.",
                        tax=self.name,
                    )
                )
            if i == len(allocations) - 1:
                portion = amount - allocated
            else:
                portion = round(amount * allocation.percentage / 100.0)
            allocated += portion
            portions.append((allocation, portion))
        return portions


class AccountTaxAllocationLine(models.Model):
    """One destination account and its share (`percentage`) of a tax's
    amount.

    TODO: improve this docstring.
    """

    _name = "cd.account.tax.allocation.line"
    _description = "Tax Allocation Line"
    _order = "sequence, id"

    invoice_tax_id = fields.Many2one("cd.account.tax", ondelete="cascade")
    refund_tax_id = fields.Many2one("cd.account.tax", ondelete="cascade")
    sequence = fields.Integer(default=10)
    account_id = fields.Many2one("cd.account.account")
    tag_ids = fields.Many2many("cd.account.tax.tag", string="Tax Tags")
    percentage = fields.Float(required=True, default=100.0)
