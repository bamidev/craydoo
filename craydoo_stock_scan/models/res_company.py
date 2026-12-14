"""Default scan modes, configured per company.

TODO: improve this docstring.
"""

from odoo import fields, models

from .stock_picking_type import SCAN_MODES


class ResCompany(models.Model):
    """Adds the default scan modes used by newly-created picking types.

    TODO: improve this docstring.
    """

    _inherit = "res.company"

    default_product_scan_mode = fields.Selection(
        SCAN_MODES, required=True, default="explicit"
    )
    default_lot_scan_mode = fields.Selection(
        SCAN_MODES, required=True, default="explicit"
    )
    default_serial_scan_mode = fields.Selection(
        SCAN_MODES, required=True, default="explicit"
    )
    default_quantity_scan_mode = fields.Selection(
        SCAN_MODES, required=True, default="explicit"
    )
