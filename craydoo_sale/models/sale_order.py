"""Sale orders.

TODO: improve this docstring.
"""

from odoo import Command, api, fields, models  # pylint: disable=no-name-in-module
from odoo.exceptions import UserError
from odoo.tools.sql import create_index


class SaleOrder(models.Model):
    """A customer order - just the data (customer, lines, amounts, the
    `cd.account.invoice` it was confirmed into). The confirming workflow
    itself (`state`/`action_confirm`) lives on `cd.sale.order.draft`.
    """

    _name = "cd.sale.order"
    _description = "Sale Order"
    _inherit = [
        "mail.thread.subject.suggested",
        "mail.activity.mixin",
        "cd.account.order.amount.mixin",
    ]
    _order = "date desc, name desc"

    name = fields.Char(required=True, copy=False)
    customer_contact_id = fields.Many2one(
        "cd.contact.info", required=True, string="Customer"
    )
    date = fields.Date(required=True, default=fields.Date.context_today)
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )

    line_ids = fields.One2many("cd.sale.order.line", "order_id", copy=True)
    invoice_id = fields.Many2one(
        "cd.account.invoice", copy=False, index=True, readonly=True
    )

    income_account_id = fields.Many2one(
        "cd.account.account",
        default=lambda self: self.env.company.default_income_account_id,
    )
    receivable_account_id = fields.Many2one(
        "cd.account.account",
        default=lambda self: self.env.company.default_receivable_account_id,
    )

    def init(self):
        result = super().init()
        create_index(
            self.env.cr,
            "cd_sale_order_date_brin_index",
            self._table,
            ["date"],
            method="brin",
        )
        return result


class SaleOrderDraft(models.Model):
    """Thin wrapper around `cd.sale.order` holding the confirming workflow
    that model itself doesn't carry: `state` and `action_confirm` live
    here. Confirming assembles a `cd.account.invoice.draft` from this
    order's lines and posts it, crediting an income account per line
    (falling back to `income_account_id`) and debiting
    `receivable_account_id`. All of the actual ledger-posting/
    tax-splitting logic lives on that draft; this only builds it.
    """

    _name = "cd.sale.order.draft"
    _inherits = {"cd.sale.order": "order_id"}
    _description = "Draft Sale Order"

    order_id = fields.Many2one("cd.sale.order", required=True, ondelete="cascade")
    active = fields.Boolean(compute="_compute_active", store=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("sent", "Sent"),
            ("cancelled", "Cancelled"),
            ("done", "Done"),
        ],
        required=True,
        default="draft",
        copy=False,
    )

    @api.depends("state")
    def _compute_active(self):
        for draft in self:
            draft.active = draft.state not in ("done", "cancelled")

    def action_confirm(self):
        """Confirm every draft in `self`, posting its invoice.

        TODO: improve this docstring.
        """
        for draft in self:
            if draft.state == "done":
                raise UserError(self.env._("This sale order is already confirmed."))
            if not draft.line_ids:
                raise UserError(self.env._("This sale order has no lines."))

            income_account = draft.income_account_id
            receivable_account = draft.receivable_account_id
            if not income_account or not receivable_account:
                raise UserError(
                    self.env._(
                        "No income/receivable account configured for this sale order, its "
                        "company, or the Sales settings."
                    )
                )

            invoice_draft = self.env["cd.account.invoice.draft"].create(
                {
                    "billing_contact_id": draft.customer_contact_id.id,
                    "date": draft.date,
                    "currency_id": draft.currency_id.id,
                    "company_id": draft.company_id.id,
                    "debit_account_id": receivable_account.id,
                    "credit_account_id": income_account.id,
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "name": line.name,
                                "product_id": line.product_id.id,
                                "quantity": line.quantity,
                                "amount_unit": line.amount_unit,
                                "tax_ids": [Command.set(line.tax_ids.ids)],
                            }
                        )
                        for line in draft.line_ids
                    ],
                }
            )
            invoice = invoice_draft.invoice_id
            invoice_draft.action_post()

            draft.invoice_id = invoice.id
            draft.state = "done"


class SaleOrderLine(models.Model):
    """A sale order line.

    TODO: improve this docstring.
    """

    _name = "cd.sale.order.line"
    _description = "Sale Order Line"
    _inherit = ["cd.account.order.line.amount.mixin"]

    order_id = fields.Many2one("cd.sale.order", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char()
    product_id = fields.Many2one("cd.product.variant")
    quantity = fields.Integer(default=1)
    currency_id = fields.Many2one(related="order_id.currency_id")
