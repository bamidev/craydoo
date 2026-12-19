"""Wizard for manually reconciling two open journal entry lines.

TODO: improve this docstring.
"""

from odoo import Command, fields, models  # pylint: disable=no-name-in-module
from odoo.exceptions import UserError


class AccountReconcileWizard(models.TransientModel):
    """Matches one open debit line against one open credit line on
    `account_id`, for `amount` (at most the smaller of the two's
    `residual_amount`). If that fully settles both sides, every
    `cd.account.reconcile.part` that ever referenced either line is
    grouped into one `cd.account.reconcile`.
    """

    _name = "cd.account.reconcile.wizard"
    _description = "Reconcile"

    account_id = fields.Many2one(
        "cd.account.account", required=True, domain=[("allow_reconciles", "=", True)]
    )
    debit_line_id = fields.Many2one(
        "cd.account.journal.entry.line",
        required=True,
        domain="[('account_id', '=', account_id), ('debit', '!=', 0), "
        "('residual_amount', '!=', 0)]",
    )
    credit_line_id = fields.Many2one(
        "cd.account.journal.entry.line",
        required=True,
        domain="[('account_id', '=', account_id), ('credit', '!=', 0), "
        "('residual_amount', '!=', 0)]",
    )
    date = fields.Date(required=True, default=fields.Date.context_today)
    amount = fields.Integer(required=True)

    def action_reconcile(self):
        """Creates the `cd.account.reconcile.part` for `amount`, grouping
        every part of either line into a `cd.account.reconcile` once
        both are fully settled.

        TODO: improve this docstring.
        """
        self.ensure_one()
        debit, credit = self.debit_line_id, self.credit_line_id
        if self.amount <= 0:
            raise UserError(self.env._("The amount to reconcile must be positive."))
        if self.amount > debit.residual_amount or self.amount > credit.residual_amount:
            raise UserError(
                self.env._("Can't reconcile more than either line's residual amount.")
            )

        self.env["cd.account.reconcile.part"].create(
            {
                "date": self.date,
                "account_id": self.account_id.id,
                "debit_line_id": debit.id,
                "credit_line_id": credit.id,
                "amount": self.amount,
            }
        )

        if debit.residual_amount == 0 and credit.residual_amount == 0:
            parts = self.env["cd.account.reconcile.part"].search(
                [
                    "|",
                    ("debit_line_id", "=", debit.id),
                    ("credit_line_id", "=", credit.id),
                ]
            )
            self.env["cd.account.reconcile"].create(
                {"part_ids": [Command.set(parts.ids)]}
            )

        return {"type": "ir.actions.act_window_close"}
