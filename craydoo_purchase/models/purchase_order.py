"""Purchase orders.

TODO: improve this docstring.
"""

from odoo import fields, models
from odoo.exceptions import UserError
from odoo.tools.sql import create_index


class PurchaseOrder(models.Model):
    """A vendor bill, in effect: posting it (`action_confirm`) creates one
    journal entry, debiting an expense account per line (falling back to
    `expense_account_id`) and crediting `payable_account_id` - the mirror
    image of `cd.account.invoice.draft.action_post`, where the constant
    side is debited (receivable) instead of credited (payable).
    """

    _name = "cd.purchase.order"
    _description = "Purchase Order"
    _inherit = [
        "mail.thread",
        "mail.thread.subject.suggested",
        "mail.activity.mixin",
        "cd.account.order.amount.mixin",
    ]
    _order = "date desc, name desc"

    name = fields.Char(required=True, copy=False, default="/")
    vendor_contact_id = fields.Many2one(
        "cd.contact.info", required=True, string="Vendor"
    )
    vendor_address_id = fields.Many2one(
        "cd.account.address", readonly=True, copy=False, ondelete="restrict"
    )
    date = fields.Date(required=True, default=fields.Date.context_today)
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("done", "Done"),
        ],
        required=True,
        default="draft",
        copy=False,
    )

    line_ids = fields.One2many("cd.purchase.order.line", "order_id", copy=True)
    entry_id = fields.Many2one(
        "cd.account.journal.entry", copy=False, index=True, readonly=True
    )

    expense_account_id = fields.Many2one(
        "cd.account.account",
        default=lambda self: self.env.company.default_expense_account_id,
    )
    payable_account_id = fields.Many2one(
        "cd.account.account",
        default=lambda self: self.env.company.default_payable_account_id,
    )

    def init(self):
        result = super().init()
        create_index(
            self.env.cr,
            "cd_purchase_order_date_brin_index",
            self._table,
            ["date"],
            method="brin",
        )
        return result

    def _tax_breakdown(self):
        """`{tax: amount}` for every tax used on this order's lines,
        amount aggregated across all lines it applies to.
        """
        self.ensure_one()
        totals = {}
        for line in self.line_ids:
            base = line.amount_unit * line.quantity
            for tax in line.tax_ids:
                totals[tax] = totals.get(tax, 0) + tax._compute_amount(
                    base, line.quantity
                )
        return totals

    def _tax_legs(self):
        """`(account, amount)` pairs (amount in minor currency units) for
        every tax used on this order, split across that tax's configured
        `cd.account.tax.allocation.line`s by `percentage`. The last
        allocation line of each tax absorbs that tax's own rounding, so
        the legs for one tax always sum to exactly that tax's amount.
        """
        self.ensure_one()
        legs = []
        for tax, amount in self._tax_breakdown().items():
            if not amount:
                continue
            allocations = tax.invoice_line_ids
            if not allocations:
                raise UserError(
                    self.env._(
                        "%(tax)s has no configured account allocation - set up where "
                        "its amount should post before confirming a purchase order with it.",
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

    def _expense_legs(self, expense_amount, fallback_account):
        """`(account, amount)` pairs (amount in minor currency units) for
        this order's pre-tax expense (`expense_amount`), split across its
        lines by the account each one resolves via
        `cd.purchase.order.line.get_default_account_id` (falling back to
        `fallback_account` when a line doesn't resolve one), then grouped.
        The last line absorbs whatever's left of `expense_amount` after the
        others, so the legs always sum to exactly `expense_amount`.
        """
        self.ensure_one()
        lines = self.line_ids
        totals = {}
        allocated = 0
        for i, line in enumerate(lines):
            account = line.get_default_account_id() or fallback_account
            if not account:
                raise UserError(
                    self.env._(
                        "%(line)s has no account configured to post to.", line=line.name
                    )
                )
            if i == len(lines) - 1:
                portion = expense_amount - allocated
            else:
                portion = line.amount_untaxed
            allocated += portion
            totals[account] = totals.get(account, 0) + portion
        return list(totals.items())

    def _journal(self, ledger):
        """The purchase journal to post to, on `ledger`."""
        journal = self.env["cd.account.journal"].search(
            [("ledger_id", "=", ledger.id), ("type", "=", "purchase")], limit=1
        )
        if not journal:
            raise UserError(
                self.env._(
                    "No purchase journal configured for %(ledger)s.",
                    ledger=ledger.name,
                )
            )
        return journal

    def _legs(self, expense_account, ledger, payable_account):
        """`(account, amount)` pairs (amount in minor currency units) for
        this order, split across expense/tax accounts - raises if any of
        them doesn't belong to `ledger`, same ledger as `payable_account`.
        """
        self.ensure_one()
        tax_legs = self._tax_legs()
        expense_amount = self.amount_total - sum(
            amount for _account, amount in tax_legs
        )
        expense_legs = self._expense_legs(expense_amount, expense_account)

        legs = expense_legs + tax_legs
        for account, _amount in legs:
            if account.ledger_id != ledger:
                raise UserError(
                    self.env._(
                        "%(account)s doesn't belong to the same ledger as %(payable_account)s.",
                        account=account.name,
                        payable_account=payable_account.name,
                    )
                )
        return legs

    def _line_vals_list(self, legs, payable_account, currency):
        """One credit line on `payable_account` (sized to the total of
        `legs`) plus one debit line per `(account, amount)` pair in
        `legs`, ready for `cd.account.journal.entry.draft.action_post`.
        """
        total = sum(amount for _account, amount in legs)
        line_vals_list = [
            {
                "account_id": payable_account.id,
                "currency_id": currency.id,
                "debit": 0,
                "credit": total,
            }
        ]
        for account, amount in legs:
            line_vals_list.append(
                {
                    "account_id": account.id,
                    "currency_id": currency.id,
                    "debit": amount,
                    "credit": 0,
                }
            )
        return line_vals_list

    def action_confirm(self):
        """Confirm every order in `self`, posting its journal entry.

        TODO: improve this docstring.
        """
        for order in self:
            if order.state == "done":
                raise UserError(self.env._("This purchase order is already confirmed."))
            if not order.line_ids:
                raise UserError(self.env._("This purchase order has no lines."))

            expense_account = order.expense_account_id
            payable_account = order.payable_account_id
            if not expense_account or not payable_account:
                raise UserError(
                    self.env._(
                        "No expense/payable account configured for this purchase order, its "
                        "company, or the Accounting settings."
                    )
                )
            ledger = payable_account.ledger_id

            order.vendor_address_id = order.vendor_contact_id.get_address()
            if order.name == "/":
                order.name = (
                    self.env["ir.sequence"].next_by_code("cd.purchase.order") or "/"
                )

            legs = order._legs(expense_account, ledger, payable_account)
            entry_draft = self.env["cd.account.journal.entry.draft"].create(
                {
                    "date": fields.Date.context_today(self),
                    "ledger_id": ledger.id,
                    "type": "purchase",
                    "billing_contact_id": order.vendor_contact_id.id,
                    "journal_id": order._journal(ledger).id,
                }
            )
            entry = entry_draft.action_post(
                order._line_vals_list(legs, payable_account, order.currency_id)
            )

            order.entry_id = entry.id
            order.date = entry.date
            order.state = "done"


class PurchaseOrderLine(models.Model):
    """A purchase order line.

    TODO: improve this docstring.
    """

    _name = "cd.purchase.order.line"
    _description = "Purchase Order Line"
    _inherit = ["cd.account.order.line.amount.mixin"]

    order_id = fields.Many2one("cd.purchase.order", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char()
    product_id = fields.Many2one("cd.product.variant")
    quantity = fields.Integer(default=1)
    currency_id = fields.Many2one(related="order_id.currency_id")

    state = fields.Selection(related="order_id.state", store=True)

    def get_default_account_id(self):
        """The account this line's expense should post to: the product
        template's own expense account, falling back to its category's -
        the same product-then-category fallback chain
        `cd.account.invoice.line.get_default_account_id` uses - leaving
        the caller (`cd.purchase.order._expense_legs`) to fall back
        further to the order's `expense_account_id` if neither resolves.
        `cd.product.variant` has no account of its own - only the
        template/category do.
        """
        self.ensure_one()
        if not self.product_id:
            return self.env["cd.account.account"]
        template = self.product_id.template_id
        return template.expense_account_id or template.category_id.expense_account_id
