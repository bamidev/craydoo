"""Stock picking types.

TODO: improve this docstring.
"""

from odoo import fields, models


class StockPickingType(models.Model):
    """A picking type.

    TODO: improve this docstring.
    """

    _name = "cd.stock.picking.type"
    _description = "Picking Type"

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    name = fields.Char(required=True, translate=True)
