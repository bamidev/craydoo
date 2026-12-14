"""Serial numbers for serial-tracked products.

TODO: improve this docstring.
"""

from odoo import fields, models


class StockSerial(models.Model):
    """A serial number for a serial-tracked `cd.product.variant`.

    TODO: improve this docstring.
    """

    _name = "cd.stock.serial"
    _description = "Stock Serial Number"
    _rec_name = "serial"

    serial = fields.Char(required=True)
    product_id = fields.Many2one("cd.product.variant", required=True)

    _unique = models.Constraint(
        "UNIQUE (product_id, serial)",
        "This serial number already exists for this product.",
    )
