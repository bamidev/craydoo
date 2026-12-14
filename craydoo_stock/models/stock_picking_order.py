"""Picking orders - documents describing stock to move, and their lines.

TODO: improve this docstring.
"""

from odoo import fields, models
from odoo.exceptions import UserError

ORDER_STATES = [
    ("draft", "Draft"),
    ("done", "Done"),
]


class StockPickingOrder(models.Model):
    """A document describing which products need to move where - mutable
    while in `draft`. Validating it creates the actual `cd.stock.transfer`s,
    one per line.
    """

    _name = "cd.stock.picking.order"
    _description = "Picking Order"

    name = fields.Char(
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code(
            "cd.stock.picking.order"
        ),
    )
    picking_type_id = fields.Many2one("cd.stock.picking.type", required=True)
    state = fields.Selection(
        ORDER_STATES, required=True, readonly=True, default="draft"
    )
    order_line_ids = fields.One2many("cd.stock.picking.order.line", "order_id")

    def action_validate(self):
        """Creates one `cd.stock.transfer` per line and marks the order
        `done`, locking it against further changes.

        TODO: improve this docstring.
        """
        for order in self:
            if order.state == "done":
                raise UserError(self.env._("This picking order is already validated."))
            if not order.order_line_ids:
                raise UserError(self.env._("Add at least one line before validating."))

            for line in order.order_line_ids:
                self.env["cd.stock.transfer"].create(
                    {
                        "date": fields.Date.context_today(self),
                        "product_id": line.product_id.id,
                        "quantity": line.quantity,
                        "location_src_id": line.location_src_id.id,
                        "location_dest_id": line.location_dest_id.id,
                        "lot_id": line.lot_id.id,
                        "serial_id": line.serial_id.id,
                    }
                )

            order.state = "done"


class StockPickingOrderDraft(models.Model):
    """A `cd.stock.picking.order` plus default source/destination
    locations used to prefill new lines.

    TODO: improve this docstring.
    """

    _name = "cd.stock.picking.order.draft"
    _inherits = {"cd.stock.picking.order": "order_id"}

    order_id = fields.Many2one("cd.stock.picking.order")

    default_location_src_id = fields.Many2one("cd.stock.location")
    default_location_dest_id = fields.Many2one("cd.stock.location")


class StockPickingOrderLine(models.Model):
    """One product movement within a `cd.stock.picking.order`.

    TODO: improve this docstring.
    """

    _name = "cd.stock.picking.order.line"
    _description = "Picking Order Line"

    order_id = fields.Many2one(
        "cd.stock.picking.order", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("cd.product.variant", required=True)
    quantity = fields.Integer(required=True)
    location_src_id = fields.Many2one("cd.stock.location", required=True)
    location_dest_id = fields.Many2one("cd.stock.location", required=True)
    plan_id = fields.Many2one("cd.stock.transfer.plan", readonly=True, copy=False)
    lot_id = fields.Many2one("cd.stock.lot")
    serial_id = fields.Many2one("cd.stock.serial")
