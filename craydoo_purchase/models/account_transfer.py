"""Adds a "Purchase Order" transfer type.

TODO: improve this docstring.
"""

from odoo import fields, models


class AccountTransfer(models.Model):
    """Adds the "Purchase Order" transfer type.

    TODO: improve this docstring.
    """

    _inherit = "cd.account.transfer"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])


class AccountTransferDraft(
    models.TransientModel
):  # pylint: disable=no-wizard-in-models
    """Adds the "Purchase Order" transfer type.

    TODO: improve this docstring.
    """

    _inherit = "cd.account.transfer.draft"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])
