"""Income/expense accounts configured per product.

TODO: improve this docstring.
"""

from odoo import fields, models


class ProductTemplate(models.Model):
    """Adds the income/expense accounts used when invoicing this product.

    TODO: improve this docstring.
    """

    _inherit = "cd.product.template"

    income_account_id = fields.Many2one("cd.account.account")
    expense_account_id = fields.Many2one("cd.account.account")
