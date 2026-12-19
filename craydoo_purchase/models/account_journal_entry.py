"""Adds a "Purchase Order" journal entry type.

TODO: improve this docstring.
"""

from odoo import fields, models


class AccountJournalEntry(models.Model):
    """Adds the "Purchase Order" journal entry type.

    TODO: improve this docstring.
    """

    _inherit = "cd.account.journal.entry"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])


class AccountJournalEntryDraft(
    models.TransientModel
):  # pylint: disable=no-wizard-in-models
    """Adds the "Purchase Order" journal entry type.

    TODO: improve this docstring.
    """

    _inherit = "cd.account.journal.entry.draft"

    type = fields.Selection(selection_add=[("purchase", "Purchase Order")])
