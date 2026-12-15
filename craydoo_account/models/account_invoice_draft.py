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

    def _tax_legs(self, invoice):
        """`(account, amount)` pairs (amount in minor currency units) for
        every tax used on `invoice`, split across that tax's configured
        `cd.account.tax.allocation.line`s by `percentage`. The last
        allocation line of each tax absorbs that tax's own rounding, so
        the legs for one tax always sum to exactly that tax's amount.
        """
        legs = []
        for tax, amount in invoice._tax_breakdown().items():
            if not amount:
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

            tax_amount = amount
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
                legs.append((allocation.account_id, portion))
        return legs

    def _revenue_legs(self, invoice, revenue_amount):
        """`(account, amount)` pairs (amount in minor currency units) for
        `invoice`'s pre-tax revenue (`revenue_amount`), split across its
        lines by each one's own `account_id`, then grouped - so e.g. two
        lines resolving to the same account end up as one leg, not two.
        The last line absorbs whatever's left of `revenue_amount` after
        the others, so the legs always sum to exactly `revenue_amount` (a
        line's own `amount_revenue` can drift from that by a cent or two,
        since tax is rounded per-tax for `_tax_legs` but per-line there).
        """
        lines = invoice.invoice_line_ids
        totals = {}
        allocated = 0
        for i, line in enumerate(lines):
            if i == len(lines) - 1:
                portion = revenue_amount - allocated
            else:
                portion = line.amount_revenue
            allocated += portion
            totals[line.account_id] = totals.get(line.account_id, 0) + portion
        return list(totals.items())

    def _legs(self, invoice, debit_account, ledger):
        """`(account, amount)` pairs (amount in minor currency units) for
        `invoice`, split across tax/revenue accounts - raises if any of
        them doesn't belong to `ledger`, same ledger as `debit_account`.
        """
        tax_legs = self._tax_legs(invoice)
        revenue_amount = invoice.amount_total - sum(
            amount for _account, amount in tax_legs
        )
        revenue_legs = self._revenue_legs(invoice, revenue_amount)

        legs = revenue_legs + tax_legs
        for account, _amount in legs:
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
        """Posts every draft in `self`: creates its `cd.account.invoice`
        transfer legs (split across tax/revenue accounts), locks the
        underlying invoice, then deletes the draft.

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

            entry = self.env["cd.account.journal.entry"].create(
                {"journal_id": draft.journal_id.id}
            )
            last_transfer = entry._create_transfer_chain(
                fields.Date.context_today(self),
                ledger,
                invoice.currency_id,
                debit_account,
                partner.contact_info_id,
                legs,
            )

            invoice.transfer_id = last_transfer.id
            invoice.date = last_transfer.date

            invoice.locked = True
            draft.unlink()

        return {
            "type": "ir.actions.act_window",
            "res_model": "cd.account.invoice",
            "view_mode": "form",
            "res_id": invoice.id,
        }
