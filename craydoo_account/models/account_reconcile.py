"""Reconciliations between debit and credit journal entry lines.

TODO: improve this docstring.
"""

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..fields import UInteger


class AccountReconcile(models.Model):
    """A group of `cd.account.reconcile.part`s that together fully settle
    the journal entry lines they reference.

    TODO: improve this docstring.
    """

    _name = "cd.account.reconcile"
    _description = "Reconcile"

    part_ids = fields.Many2many("cd.account.reconcile.part")


class AccountReconcilePart(models.Model):
    """One matched amount between a debit line and a credit line on the
    same account.

    TODO: improve this docstring.
    """

    _name = "cd.account.reconcile.part"
    _description = "Reconcile Part"

    date = fields.Date(required=True, readonly=True, default=fields.Date.context_today)
    account_id = fields.Many2one("cd.account.account", required=True, readonly=True)
    debit_line_id = fields.Many2one(
        "cd.account.journal.entry.line", required=True, readonly=True
    )
    credit_line_id = fields.Many2one(
        "cd.account.journal.entry.line", required=True, readonly=True
    )
    amount = UInteger(required=True, readonly=True)

    @api.constrains("account_id", "debit_line_id", "credit_line_id")
    def _check_accounts(self):
        for rec in self:
            if not rec.account_id.allow_reconciles:
                raise ValidationError(
                    self.env._(
                        "%(account)s doesn't allow reconciliation.",
                        account=rec.account_id.name,
                    )
                )
            if (
                rec.debit_line_id.account_id != rec.account_id
                or not rec.debit_line_id.debit
            ):
                raise ValidationError(
                    self.env._(
                        "The debit line must be a debit on %(account)s.",
                        account=rec.account_id.name,
                    )
                )
            if (
                rec.credit_line_id.account_id != rec.account_id
                or not rec.credit_line_id.credit
            ):
                raise ValidationError(
                    self.env._(
                        "The credit line must be a credit on %(account)s.",
                        account=rec.account_id.name,
                    )
                )
