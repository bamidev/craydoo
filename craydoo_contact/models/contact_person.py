"""People, one of the contact kinds mixed into `cd.contact.info`.

TODO: improve this docstring.
"""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ContactPerson(models.Model):
    """A person-type contact.

    TODO: improve this docstring.
    """

    _name = "cd.contact.person"
    _description = "Person"
    _inherit = ["cd.contact.mixin"]
    _inherits = {"cd.contact.partner": "partner_id"}
    _order = "name, first_name"

    partner_id = fields.Many2one(
        "cd.contact.partner", required=True, ondelete="cascade", copy=False
    )
    first_name = fields.Char()
    function = fields.Char(string="Job Position")
    infix = fields.Char()
    salutation = fields.Selection(
        [
            ("mr", "Mr."),
            ("mrs", "Mrs."),
            ("ms", "Ms."),
            ("mx", "Mx."),
            ("dr", "Dr."),
        ]
    )

    @api.depends("salutation", "first_name", "infix", "name")
    def _compute_display_name(self):
        salutations = dict(self._fields["salutation"].selection)
        for person in self:
            parts = [
                salutations.get(person.salutation),
                person.first_name,
                person.infix,
                person.name,
            ]
            person.contact_info_id.display_name = " ".join(p for p in parts if p)
            person.display_name = person.contact_info_id.display_name

    @api.constrains("first_name", "name")
    def _check_first_or_last_name(self):
        for person in self:
            if not (person.first_name or person.name):
                raise ValidationError(self.env._("Set at least a first or last name."))
