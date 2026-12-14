"""Tags grouping taxes/accounts for reporting purposes.

TODO: improve this docstring.
"""

from odoo import fields, models


class AccountTaxTag(models.Model):
    """A label applied to taxes or accounts, used to group them for
    reporting.

    TODO: improve this docstring.
    """

    _name = "cd.account.tax.tag"
    _description = "Tax Tag"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    applicability = fields.Selection(
        [
            ("taxes", "Taxes"),
            ("accounts", "Accounts"),
        ],
        required=True,
        default="taxes",
    )
    tax_negate = fields.Boolean(string="Negate Tax Balance")
    color = fields.Integer()
    active = fields.Boolean(default=True)
