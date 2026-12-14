"""Journals - named, typed groupings of transfers within a ledger."""

from odoo import api, fields, models


class AccountJournal(models.Model):
    """A named, typed grouping of transfers within a ledger (e.g. Sales,
    Purchases, Bank, Miscellaneous).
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


class AccountJournalEntry(models.Model):
    """A journal document - the first `cd.account.transfer` of a linked
    chain (`transfer_id`), together with the rest of that chain
    (`line_ids`, related to `transfer_id.linked_ids`).
    """

    _name = "cd.account.journal.entry"
    _description = "Journal Entry"

    journal_id = fields.Many2one("cd.account.journal", required=True, readonly=True)
    transfer_id = fields.Many2one("cd.account.transfer", required=True, readonly=True)
    line_ids = fields.Many2many("cd.account.transfer", related="transfer_id.linked_ids")

    @api.model_create_multi
    def create(self, vals_list):
        entries = super().create(vals_list)
        for entry in entries:
            (entry.transfer_id | entry.transfer_id.linked_ids)._compute_entry_id()
        return entries
