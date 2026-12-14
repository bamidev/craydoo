"""Stock locations - where stock is kept or moves to/from.

TODO: improve this docstring.
"""

from odoo import fields, models

LOCATION_USAGES = [
    ("internal", "Internal"),
    ("customer", "Customer"),
    ("supplier", "Supplier"),
]


class StockLocation(models.Model):
    """A place stock can be in - internal, or a customer's/supplier's.

    TODO: improve this docstring.
    """

    _name = "cd.stock.location"
    _description = "Stock Location"

    name = fields.Char(required=True)
    usage = fields.Selection(LOCATION_USAGES, required=True, default="internal")
    warehouse_id = fields.Many2one("cd.stock.warehouse")
