"""Product categories.

TODO: improve this docstring.
"""

from odoo import fields, models


class ProductCategory(models.Model):
    """A product category.

    TODO: improve this docstring.
    """

    _name = "cd.product.category"
    _description = "Product Category"

    name = fields.Char(required=True)
    attributes_definition = fields.PropertiesDefinition()
