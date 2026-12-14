"""Lot numbers for lot-tracked products.

TODO: improve this docstring.
"""

from odoo import fields, models


class StockLot(models.Model):
    """A lot number for a lot-tracked `cd.product.variant`.

    TODO: improve this docstring.
    """

    _name = "cd.stock.lot"
    _description = "Stock Lot"

    name = fields.Char(required=True)
    product_id = fields.Many2one("cd.product.variant", required=True)

    _unique = models.Constraint(
        "UNIQUE (product_id, name)", "This lot already exists for this product."
    )
