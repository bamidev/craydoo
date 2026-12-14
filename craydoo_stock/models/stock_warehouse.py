"""Warehouses, grouping stock locations.

TODO: improve this docstring.
"""

from odoo import fields, models


class StockWarehouse(models.Model):
    """A warehouse, grouping `cd.stock.location`s.

    TODO: improve this docstring.
    """

    _name = "cd.stock.warehouse"
    _description = "Warehouse"

    name = fields.Char(required=True)
    location_ids = fields.One2many("cd.stock.location", "warehouse_id")
