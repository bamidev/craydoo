"""Shared order/order-line amount computation mixins.

TODO: improve this docstring.
"""

from odoo import api, fields, models

from ..fields import UInteger


class AccountOrderAmountMixin(models.AbstractModel):
    """Shared header-level amount fields for order-like documents (e.g.
    `cd.purchase.order`, `cd.sale.order`): `amount_untaxed`/`amount_tax`/
    `amount_total`, aggregated from a `line_ids` of records that mix in
    `cd.account.order.line.amount.mixin`, plus their `_currency` variants
    for display. Inheriting models must provide `line_ids` and
    `currency_id` themselves.
    """

    _name = "cd.account.order.amount.mixin"
    _description = "Order Amount Mixin"

    amount_untaxed = UInteger(compute="_compute_amounts", store=True)
    amount_tax = UInteger(compute="_compute_amounts", store=True)
    amount_total = UInteger(compute="_compute_amounts", store=True)
    amount_untaxed_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )
    amount_tax_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )
    amount_total_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )

    @api.depends("amount_untaxed", "amount_tax", "amount_total", "currency_id")
    def _compute_amount_currency(self):
        for rec in self:
            factor = 10**rec.currency_id.decimal_places if rec.currency_id else 1
            rec.amount_untaxed_currency = rec.amount_untaxed / factor
            rec.amount_tax_currency = rec.amount_tax / factor
            rec.amount_total_currency = rec.amount_total / factor

    @api.depends("line_ids.amount_untaxed", "line_ids.amount_tax")
    def _compute_amounts(self):
        for rec in self:
            rec.amount_untaxed = sum(rec.line_ids.mapped("amount_untaxed"))
            rec.amount_tax = sum(rec.line_ids.mapped("amount_tax"))
            rec.amount_total = rec.amount_untaxed + rec.amount_tax


class AccountOrderLineAmountMixin(models.AbstractModel):
    """Shared line-level amount fields for order-like documents' lines
    (e.g. `cd.purchase.order.line`, `cd.sale.order.line`): `amount_unit`,
    `tax_ids`, and the `amount_untaxed`/`amount_tax`/`amount_total` they
    compute into, plus their `_currency` variants for display (with
    `amount_unit_currency` invertible, so it can be edited directly).
    Inheriting models must provide `quantity` and `currency_id`
    themselves - `currency_id` is usually related to the parent order's.
    """

    _name = "cd.account.order.line.amount.mixin"
    _description = "Order Line Amount Mixin"

    amount_unit = UInteger(required=True, default=0)
    tax_ids = fields.Many2many("cd.account.tax")

    amount_untaxed = UInteger(compute="_compute_amounts")
    amount_tax = UInteger(compute="_compute_amounts")
    amount_total = UInteger(compute="_compute_amounts")
    amount_unit_currency = fields.Monetary(
        compute="_compute_amount_currency",
        inverse="_inverse_amount_unit_currency",
        currency_field="currency_id",
    )
    amount_untaxed_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )
    amount_tax_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )
    amount_total_currency = fields.Monetary(
        compute="_compute_amount_currency", currency_field="currency_id"
    )

    @api.depends(
        "amount_unit", "amount_untaxed", "amount_tax", "amount_total", "currency_id"
    )
    def _compute_amount_currency(self):
        for line in self:
            factor = 10**line.currency_id.decimal_places if line.currency_id else 1
            line.amount_unit_currency = line.amount_unit / factor
            line.amount_untaxed_currency = line.amount_untaxed / factor
            line.amount_tax_currency = line.amount_tax / factor
            line.amount_total_currency = line.amount_total / factor

    @api.depends("quantity", "amount_unit", "tax_ids")
    def _compute_amounts(self):
        for line in self:
            _amount, tax_amount, total_amount = line.tax_ids.compute_all(
                line.amount_unit, quantity=line.quantity
            )
            line.amount_total = total_amount
            line.amount_tax = tax_amount
            line.amount_untaxed = total_amount - tax_amount

    def _inverse_amount_unit_currency(self):
        for line in self:
            factor = 10**line.currency_id.decimal_places if line.currency_id else 1
            line.amount_unit = round(line.amount_unit_currency * factor)
