"""Invoice drafts, posted into immutable accounting transfers.

TODO: improve this docstring.
"""

from odoo import api, fields, models
from odoo.exceptions import UserError

from .account_invoice import INVOICE_TYPES

INVOICE_FIELD_NAMES = [
    "name",
    "invoice_type",
    "language_id",
    "date",
    "due_date",
    "currency_id",
    "company_id",
    "invoice_line_ids",
]


class AccountInvoiceDraft(models.Model):
    """Thin wrapper around `cd.account.invoice`, same shape as
    `cd.contact.mixin`/`cd.contact.info`: this is where an invoice is built
    up and configured with the accounts to post to, while the underlying
    `cd.account.invoice` holds the real (eventually locked) data.
    """

    _name = "cd.account.invoice.draft"
    _inherits = {"cd.account.invoice": "invoice_id"}
    _description = "Invoice Draft"

    invoice_id = fields.Many2one(
        "cd.account.invoice", required=True, ondelete="cascade", copy=False
    )
    billing_partner_id = fields.Many2one(
        "cd.contact.partner", required=True, string="Billing to"
    )
    invoice_type = fields.Selection(INVOICE_TYPES, required=True)

    journal_id = fields.Many2one(
        "cd.account.journal",
        required=True,
        compute="_compute_journal_id",
        store=True,
        readonly=False,
        precompute=True,
    )

    @api.depends("invoice_type", "company_id")
    def _compute_journal_id(self):
        """The first journal matching this draft's own `invoice_type`, on
        its own `company_id`'s ledger - a plain default a user can still
        override, same as `journal_id`'s own `readonly=False`.
        """
        for draft in self:
            draft.journal_id = self.env["cd.account.journal"].search(
                [
                    ("ledger_id", "=", draft.company_id.account_ledger_id.id),
                    ("type", "=", draft.invoice_type),
                ],
                limit=1,
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("invoice_id"):
                invoice_vals = {f: vals[f] for f in INVOICE_FIELD_NAMES if f in vals}
                partner = self.env["cd.contact.partner"].browse(
                    vals.get("billing_partner_id")
                )
                contact = partner.contact_info_id
                invoice_vals["billing_address_id"] = contact.get_address().id
                invoice_vals.setdefault("language_id", contact.primary_language_id.id)
                vals["invoice_id"] = (
                    self.env["cd.account.invoice"].create(invoice_vals).id
                )
        return super().create(vals_list)

    def _line_tax_legs(self, line):
        """`(account, amount, tag_ids)` triples (amount in minor currency
        units) for `line`'s own tax, split across each tax's configured
        `cd.account.tax.allocation.line`s by `percentage` - each leg keeps
        its allocation's own `tag_ids`, for the VAT report to group by
        later. The last allocation line of each tax absorbs that tax's
        own rounding, so one line's legs for one tax always sum to
        exactly that tax's amount on that line.
        """
        legs = []
        base = line.amount_unit * line.quantity
        for tax in line.tax_ids:
            tax_amount = tax._compute_amount(base, line.quantity)
            if not tax_amount:
                continue
            allocations = tax.invoice_line_ids
            if not allocations:
                raise UserError(
                    self.env._(
                        "%(tax)s has no configured account allocation - set up where "
                        "its amount should post before invoicing with it.",
                        tax=tax.name,
                    )
                )

            allocated = 0
            for i, allocation in enumerate(allocations):
                if not allocation.account_id:
                    raise UserError(
                        self.env._(
                            "One of %(tax)s's allocations has no destination account.",
                            tax=tax.name,
                        )
                    )
                if i == len(allocations) - 1:
                    portion = tax_amount - allocated
                else:
                    portion = round(tax_amount * allocation.percentage / 100.0)
                allocated += portion
                legs.append((allocation.account_id, portion, allocation.tag_ids))
        return legs

    def _legs(self, invoice, debit_account, ledger):
        """`(account, amount, tag_ids, source)` quadruples (amount in
        minor currency units) for `invoice`, one revenue leg per invoice
        line plus whatever tax legs that line's own taxes split into -
        lines are never combined, even when two share an account. Every
        leg's `source` is the invoice line it came from, revenue or tax
        alike, so the Aged Partner Balance report can later trace a
        transfer back to its invoice for a due date. Raises if any
        resulting account doesn't belong to `ledger`, same ledger as
        `debit_account`.
        """
        no_tags = self.env["cd.account.tax.tag"]
        legs = []
        for line in invoice.invoice_line_ids:
            legs.append((line.account_id, line.amount_revenue, no_tags, line))
            legs.extend(
                (account, amount, tag_ids, line)
                for account, amount, tag_ids in self._line_tax_legs(line)
            )

        for account, _amount, _tag_ids, _source in legs:
            if account.ledger_id != ledger:
                raise UserError(
                    self.env._(
                        "%(account)s doesn't belong to the same ledger as %(debit_account)s.",
                        account=account.name,
                        debit_account=debit_account.name,
                    )
                )
        return legs

    def _debit_account(self, invoice, partner):
        """The receivable (sale) or payable (purchase) account to post
        `invoice` to, from `partner`'s own configured account, falling
        back to the company's default for that invoice type.
        """
        if invoice.invoice_type == "sale":
            return (
                partner.receivable_account_id
                or self.env.company.default_receivable_account_id
            )
        return partner.payable_account_id or self.env.company.default_payable_account_id

    def action_post(self):
        """Posts every draft in `self`: creates its `cd.account.invoice`'s
        journal entry (one debit line for the receivable/payable account,
        one credit line per tax/revenue split), locks the underlying
        invoice, then deletes the draft.

        TODO: improve this docstring.
        """
        for draft in self:
            if draft.invoice_id.locked:
                raise UserError(self.env._("This invoice is already posted."))

            invoice = draft.invoice_id
            partner = draft.billing_partner_id
            debit_account = self._debit_account(invoice, partner)
            if not debit_account:
                raise UserError(
                    self.env._(
                        "No receivable/payable account configured for "
                        "%(partner)s or the company.",
                        partner=partner.display_name,
                    )
                )
            ledger = debit_account.ledger_id

            invoice.billing_address_id = partner.contact_info_id.get_address()
            if invoice.name == "/":
                invoice.name = (
                    self.env["ir.sequence"].next_by_code("cd.account.invoice") or "/"
                )

            legs = self._legs(invoice, debit_account, ledger)
            total = sum(amount for _account, amount, _tag_ids, _source in legs)
            line_vals_list = [
                {
                    "account_id": debit_account.id,
                    "currency_id": invoice.currency_id.id,
                    "debit": total,
                    "credit": 0,
                }
            ]
            for account, amount, tag_ids, source in legs:
                line_vals_list.append(
                    {
                        "account_id": account.id,
                        "currency_id": invoice.currency_id.id,
                        "debit": 0,
                        "credit": amount,
                        "source_model": source._name,
                        "source_record_id": source.id,
                        "tax_tag_ids": tag_ids.ids,
                    }
                )

            entry_draft = self.env["cd.account.journal.entry.draft"].create(
                {
                    "date": fields.Date.context_today(self),
                    "ledger_id": ledger.id,
                    "type": "invoice",
                    "billing_contact_id": partner.contact_info_id.id,
                    "journal_id": draft.journal_id.id,
                }
            )
            entry = entry_draft.action_post(line_vals_list)

            invoice.entry_id = entry.id
            invoice.date = entry.date

            invoice.locked = True
            draft.unlink()

        return {
            "type": "ir.actions.act_window",
            "res_model": "cd.account.invoice",
            "view_mode": "form",
            "res_id": invoice.id,
        }
