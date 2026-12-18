"""Journals - named, typed groupings of transfers within a ledger."""

from odoo import Command, fields, models  # pylint: disable=no-name-in-module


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
    chain (`first_transfer_id`), together with the rest of that chain
    (`line_ids`, related to `first_transfer_id.linked_ids`).
    """

    _name = "cd.account.journal.entry"
    _description = "Journal Entry"

    journal_id = fields.Many2one("cd.account.journal", required=True)
    first_transfer_id = fields.Many2one("cd.account.transfer", readonly=True)
    line_ids = fields.Many2many(
        "cd.account.transfer", related="first_transfer_id.linked_ids"
    )

    def _create_transfer_chain(
        self, date, ledger, currency, debit_account, billing_contact, legs
    ):  # pylint: disable=too-many-arguments,too-many-positional-arguments
        """Creates a `cd.account.transfer` for each `(account, amount,
        tag_ids, source)` quadruple in `legs`, chained via
        `backward_link_id` and all attached to this entry, sets
        `first_transfer_id` to the chain's root, and returns its last
        transfer.
        """
        self.ensure_one()
        first_transfer = None
        last_transfer = None
        for account, amount, tag_ids, source in legs:
            transfer_draft = self.env["cd.account.transfer.draft"].create(
                {
                    "date": date,
                    "ledger_id": ledger.id,
                    "type": "invoice",
                    "amount": amount,
                    "currency_id": currency.id,
                    "debit_account_id": debit_account.id,
                    "credit_account_id": account.id,
                    "backward_link_id": last_transfer.id if last_transfer else False,
                    "billing_contact_id": billing_contact.id,
                    "entry_id": self.id,
                    "tax_tag_ids": [Command.set(tag_ids.ids)],
                    "source_model": source._name if source else False,
                    "source_record_id": source.id,
                }
            )
            last_transfer = transfer_draft.action_post()
            first_transfer = first_transfer or last_transfer
        self.first_transfer_id = first_transfer.id
        return last_transfer
