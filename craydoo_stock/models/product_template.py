"""Product template tracking-enable workflow.

TODO: improve this docstring.
"""

from odoo import models


class ProductTemplate(models.Model):
    """Adds the tracking-enable workflow to `cd.product.template`.

    TODO: improve this docstring.
    """

    _inherit = "cd.product.template"

    def _action_open_enable_tracking_wizard(self, field_name):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "cd.product.template.enable.tracking.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_template_id": self.id,
                "default_field_name": field_name,
            },
        }

    def _stock_has_transfers(self):
        self.ensure_one()
        return bool(
            self.env["cd.stock.transfer"].search_count(
                [
                    ("product_id", "in", self.variant_ids.ids),
                ]
            )
        )

    def action_enable_track_by_serial(self):
        """Enable `track_by_serial`, or open the copy-product wizard if
        this template already has stock transfers.

        TODO: improve this docstring.
        """
        self.ensure_one()
        if self._stock_has_transfers():
            return self._action_open_enable_tracking_wizard("track_by_serial")
        self.track_by_serial = True
        return None
