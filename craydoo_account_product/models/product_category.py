"""Default income/expense accounts configured per product category.

TODO: improve this docstring.
"""

from odoo import fields, models


class ProductCategory(models.Model):
    """Adds the default income/expense accounts for products in this
    category.

    TODO: improve this docstring.
    """

    _inherit = "cd.product.category"

    income_account_id = fields.Many2one("cd.account.account")
    expense_account_id = fields.Many2one("cd.account.account")
