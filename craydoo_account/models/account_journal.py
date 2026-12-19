"""Journals - named, typed groupings of journal entries within a ledger."""

from odoo import fields, models


class AccountJournal(models.Model):
    """A named, typed grouping of journal entries within a ledger (e.g.
    Sales, Purchases, Bank, Miscellaneous).
    """

    _name = "cd.account.journal"
    _description = "Journal"
    _order = "ledger_id, code"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, size=8)
    type = fields.Selection(
        [
            ("sale", "Sales"),
            ("purchase", "Purchases"),
            ("bank", "Bank"),
            ("misc", "Miscellaneous"),
        ],
        required=True,
        default="misc",
    )
    ledger_id = fields.Many2one("cd.account.ledger", required=True)

    _code_unique_per_ledger = models.Constraint(
        "UNIQUE(ledger_id, code)", "A journal code can only appear once per ledger."
    )
