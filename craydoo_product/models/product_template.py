"""Product templates - the shared definition behind one or more variants.

TODO: improve this docstring.
"""

from odoo import fields, models


class ProductTemplate(models.Model):
    """A product definition, shared by its `cd.product.variant`s.

    TODO: improve this docstring.
    """

    _name = "cd.product.template"
    _inherit = ["mail.thread"]
    _description = "Product Template"

    name = fields.Char(required=True)
    image = fields.Image()
    uom_id = fields.Many2one("uom.uom")
    track_by_serial = fields.Boolean(required=True, default=False, readonly=True)
    track_by_lot = fields.Boolean(required=True, default=False)
    category_id = fields.Many2one("cd.product.category")
    attributes = fields.Properties(
        definition_record="category_id", definition_record_field="attributes_definition"
    )
    variant_ids = fields.One2many("cd.product.variant", "template_id")
