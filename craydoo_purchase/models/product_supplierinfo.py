"""Vendor pricelists.

TODO: improve this docstring.
"""

from odoo import api, fields, models

from odoo.addons.craydoo_account.fields import (  # pylint: disable=import-error,no-name-in-module
    UInteger,
)


class ProductTemplate(models.Model):
    """Adds `supplierinfo_ids` to `cd.product.template`.

    TODO: improve this docstring.
    """

    _inherit = "cd.product.template"

    supplierinfo_ids = fields.One2many("cd.product.supplierinfo", "template_id")


class ProductSupplierinfo(models.Model):
    """One vendor a product can be restocked from - a product can list
    several, each with its own price, so a company isn't limited to a
    single fixed vendor per product.
    """

    _name = "cd.product.supplierinfo"
    _description = "Vendor Pricelist"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    template_id = fields.Many2one(
        "cd.product.template", required=True, ondelete="cascade"
    )
    partner_id = fields.Many2one("cd.contact.info", required=True, string="Vendor")
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )
    price = UInteger(required=True, default=0)
    price_currency = fields.Monetary(
        compute="_compute_price_currency",
        inverse="_inverse_price_currency",
        currency_field="currency_id",
    )
    min_quantity = fields.Integer(required=True, default=1)
    delay = fields.Integer(required=True, default=0, string="Delivery Lead Time (days)")

    @api.depends("price", "currency_id")
    def _compute_price_currency(self):
        for info in self:
            factor = 10**info.currency_id.decimal_places if info.currency_id else 1
            info.price_currency = info.price / factor

    def _inverse_price_currency(self):
        for info in self:
            factor = 10**info.currency_id.decimal_places if info.currency_id else 1
            info.price = round(info.price_currency * factor)
