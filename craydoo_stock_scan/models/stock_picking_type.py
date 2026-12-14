"""Stock picking type scan-mode settings.

TODO: improve this docstring.
"""

from odoo import fields, models

SCAN_MODES = [
    ("explicit", "Explicit"),
    ("optional", "Optional"),
    ("verify", "Verify"),
]


class StockPickingType(models.Model):
    """Adds scan-mode settings to a picking type.

    TODO: improve this docstring.
    """

    _inherit = "cd.stock.picking.type"

    product_scan_mode = fields.Selection(
        SCAN_MODES,
        required=True,
        default=lambda self: self.env.company.default_product_scan_mode,
    )
    lot_scan_mode = fields.Selection(
        SCAN_MODES,
        required=True,
        default=lambda self: self.env.company.default_lot_scan_mode,
    )
    serial_scan_mode = fields.Selection(
        SCAN_MODES,
        required=True,
        default=lambda self: self.env.company.default_serial_scan_mode,
    )
    quantity_scan_mode = fields.Selection(
        SCAN_MODES,
        required=True,
        default=lambda self: self.env.company.default_quantity_scan_mode,
    )
