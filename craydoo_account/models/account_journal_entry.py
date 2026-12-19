"""Journal entries (double-entry ledger postings) and their lines.

TODO: improve this docstring.
"""

from odoo import Command, api, fields, models  # pylint: disable=no-name-in-module
from odoo.exceptions import UserError
from odoo.tools import SQL
from odoo.tools.sql import create_index

from ..fields import UInteger

ENTRY_TYPES = [
    ("invoice", "Invoice"),
]

ENTRY_IMMUTABLE_COLUMNS = [
    "name",
    "date",
    "ledger_id",
    "type",
    "billing_contact_id",
    "journal_id",
]
# Every real column of cd.account.journal.entry.line except source_model/
# source_record_id/tax_tag_ids, which stay freely writable - the first two
# so a correction doesn't need a whole new entry, the M2M because it isn't
# a real column here anyway (separate relation table).
LINE_IMMUTABLE_COLUMNS = ["entry_id", "account_id", "debit", "credit"]


def _immutable_sql(table, immutable_columns):
    """A trigger that rejects DELETE, and rejects UPDATE of any column
    named in `immutable_columns` - shared by every journal-entry-related
    table that needs to be immutable once created, as a backstop against
    anything that goes around the ORM.
    `table`/`immutable_columns` are always this module's own hardcoded
    names, never external input, so plain string formatting is fine here.
    """
    function = f"{table}_immutable"
    old_row = ", ".join(f"OLD.{column}" for column in immutable_columns)
    new_row = ", ".join(f"NEW.{column}" for column in immutable_columns)
    return SQL(f"""
        CREATE OR REPLACE FUNCTION {function}()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Accounting history cannot be deleted';
            ELSIF ROW({new_row}) IS DISTINCT FROM ROW({old_row}) THEN
                RAISE EXCEPTION 'Accounting history cannot be changed';
            END IF;
            RETURN NEW;
        END;
        $$;
        DROP TRIGGER IF EXISTS {function} ON {table};
        CREATE TRIGGER {function}
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION {function}();
    """)


def _convert_to_ledger_amount(amount, currency, ledger_currency, company):
    """`amount` (minor units of `currency`) converted to `ledger_currency`
    at today's rate, in `ledger_currency`'s own minor units.
    """
    converted = currency._convert(
        amount / 10**currency.decimal_places,
        ledger_currency,
        company,
        fields.Date.context_today(currency),
    )
    return round(converted * 10**ledger_currency.decimal_places)


class AccountJournalEntry(models.Model):
    """A balanced double-entry posting: `line_ids`' debit total always
    equals their credit total, checked once by
    `cd.account.journal.entry.draft.action_post` before this (or any of
    its lines) is created. Immutable from that point on - a journal
    entry is a historical fact, not something to revise after posting.
    Blocked at both the ORM level (`write`/`unlink` below) and, as a
    backstop against anything that goes around the ORM, by a Postgres
    trigger (`_auto_init`) that rejects every update/delete
    unconditionally.
    """

    _name = "cd.account.journal.entry"
    _description = "Journal Entry"
    _inherit = ["mail.thread.main.attachment"]
    _order = "id"
    _rec_name = "name"

    name = fields.Char(required=True, readonly=True, copy=False, unique=True)

    date = fields.Date(required=True, readonly=True, default=fields.Date.context_today)
    ledger_id = fields.Many2one("cd.account.ledger", required=True, readonly=True)
    type = fields.Selection(ENTRY_TYPES, required=True, readonly=True)
    billing_contact_id = fields.Many2one("cd.contact.info", readonly=True, index=True)
    journal_id = fields.Many2one("cd.account.journal", required=True, readonly=True)

    line_ids = fields.One2many(
        "cd.account.journal.entry.line", "entry_id", readonly=True
    )

    def _auto_init(self):
        result = super()._auto_init()
        self.env.cr.execute(_immutable_sql(self._table, ENTRY_IMMUTABLE_COLUMNS))
        return result

    def init(self):
        result = super().init()
        create_index(
            self.env.cr,
            "cd_account_journal_entry_date_brin_index",
            self._table,
            ["date"],
            method="brin",
        )
        return result

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = (
                self.env["ir.sequence"].next_by_code("cd.account.journal.entry") or "/"
            )
        return super().create(vals_list)

    def unlink(self):  # pylint: disable=method-required-super
        raise UserError(  # pylint: disable=no-raise-unlink
            self.env._("Accounting history cannot be deleted.")
        )

    def write(self, vals):  # pylint: disable=method-required-super
        raise UserError(self.env._("Accounting history cannot be changed."))


class AccountJournalEntryLine(models.Model):
    """One account's debit or credit amount within a
    `cd.account.journal.entry` - exactly one of `debit`/`credit` is
    nonzero, the same convention as Odoo's own `account.move.line`.
    Immutable the same way as its entry, except `source_model`/
    `source_record_id` and `tax_tag_ids` (see `write` below).
    """

    _name = "cd.account.journal.entry.line"
    _description = "Journal Entry Line"
    _order = "id"

    entry_id = fields.Many2one(
        "cd.account.journal.entry",
        required=True,
        readonly=True,
        index=True,
        ondelete="restrict",
    )
    account_id = fields.Many2one(
        "cd.account.account", required=True, readonly=True, ondelete="restrict"
    )
    debit = UInteger(readonly=True)
    credit = UInteger(readonly=True)
    source_model = fields.Char(readonly=True)
    source_record_id = fields.Many2oneReference(
        readonly=True, model_field="source_model"
    )
    tax_tag_ids = fields.Many2many(
        "cd.account.tax.tag",
        help="VAT-report boxes this line counts toward - freely editable "
        "afterwards, unlike every other field here, so a mis-tagged box "
        "can still be corrected without a correcting entry.",
    )

    debit_reconcile_part_ids = fields.One2many(
        "cd.account.reconcile.part", "debit_line_id"
    )
    credit_reconcile_part_ids = fields.One2many(
        "cd.account.reconcile.part", "credit_line_id"
    )
    reconciled_amount = fields.Integer(compute="_compute_residual_amount", store=True)
    residual_amount = fields.Integer(compute="_compute_residual_amount", store=True)

    _debit_xor_credit = models.Constraint(
        "CHECK ((debit = 0) != (credit = 0))",
        "A line is either a debit or a credit, never both, never neither.",
    )

    def _auto_init(self):
        result = super()._auto_init()
        self.env.cr.execute(_immutable_sql(self._table, LINE_IMMUTABLE_COLUMNS))
        return result

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line in lines:
            year = line.entry_id.date.year
            field = "debit_total" if line.debit else "credit_total"
            line._bump_fiscal_year_balance(
                line.account_id.id, year, field, line.debit or line.credit
            )
        return lines

    def _bump_fiscal_year_balance(self, account_id, year, field, amount):
        """`sudo()` throughout - regular users can only read
        `cd.account.fiscal.year`/`cd.account.fiscal.year.account.balance`,
        but still need to be able to post invoices, which bumps them.
        """
        fiscal_year_model = self.env["cd.account.fiscal.year"].sudo()
        fiscal_year = fiscal_year_model.search([("year", "=", year)])
        if not fiscal_year:
            fiscal_year = fiscal_year_model.create({"year": year})

        balance_model = self.env["cd.account.fiscal.year.account.balance"].sudo()
        balance = balance_model.search(
            [
                ("fiscal_year_id", "=", fiscal_year.id),
                ("account_id", "=", account_id),
            ]
        )
        if not balance:
            balance = balance_model.create(
                {"fiscal_year_id": fiscal_year.id, "account_id": account_id}
            )
        balance[field] = balance[field] + amount

    @api.depends(
        "debit",
        "credit",
        "debit_reconcile_part_ids.amount",
        "credit_reconcile_part_ids.amount",
    )
    def _compute_residual_amount(self):
        for line in self:
            reconciled = sum(line.debit_reconcile_part_ids.mapped("amount")) + sum(
                line.credit_reconcile_part_ids.mapped("amount")
            )
            line.reconciled_amount = reconciled
            line.residual_amount = line.debit + line.credit - reconciled

    def unlink(self):  # pylint: disable=method-required-super
        raise UserError(  # pylint: disable=no-raise-unlink
            self.env._("Accounting history cannot be deleted.")
        )

    def write(self, vals):
        if set(vals) & set(LINE_IMMUTABLE_COLUMNS):
            raise UserError(self.env._("Accounting history cannot be changed."))
        return super().write(vals)


class AccountJournalEntryDraft(
    models.TransientModel
):  # pylint: disable=no-wizard-in-models
    """A manually-built-up journal entry's header, not yet backed by any
    `cd.account.journal.entry` - mutable, holding its own copies of the
    fields the real entry would otherwise hold. Its lines are never
    persisted as records of their own - `action_post` takes them as
    plain dicts, since nothing but `action_post` itself ever needs to
    see them as anything more than that.
    """

    _name = "cd.account.journal.entry.draft"
    _description = "Draft Journal Entry"

    date = fields.Date(required=True, default=fields.Date.context_today)
    ledger_id = fields.Many2one("cd.account.ledger", required=True)
    type = fields.Selection(ENTRY_TYPES, required=True)
    billing_contact_id = fields.Many2one("cd.contact.info", index=True)
    journal_id = fields.Many2one("cd.account.journal", required=True)

    def action_post(self, line_vals_list):
        """Converts every line in `line_vals_list` (a list of dicts,
        each with `account_id`/`debit`/`credit`/`currency_id` and
        optionally `source_model`/`source_record_id`/`tax_tag_ids`) to
        this draft's ledger's currency, checks the result balances
        (total debit equals total credit), and only then creates the
        real, immediately-immutable entry and its lines - then deletes
        itself. Returns the created entry.
        """
        self.ensure_one()
        ledger_currency = self.ledger_id.currency_id
        total_debit = total_credit = 0
        resolved = []
        for vals in line_vals_list:
            currency = self.env["res.currency"].browse(vals["currency_id"])
            debit, credit = self._ledger_amounts(
                vals.get("debit", 0), vals.get("credit", 0), currency, ledger_currency
            )
            total_debit += debit
            total_credit += credit
            resolved.append((vals, debit, credit))

        if total_debit != total_credit:
            raise UserError(
                self.env._(
                    "A journal entry's lines must balance - total debit "
                    "(%(debit)s) doesn't match total credit (%(credit)s).",
                    debit=total_debit,
                    credit=total_credit,
                )
            )

        entry = self.env["cd.account.journal.entry"].create(
            {
                "date": self.date,
                "ledger_id": self.ledger_id.id,
                "type": self.type,
                "billing_contact_id": self.billing_contact_id.id,
                "journal_id": self.journal_id.id,
            }
        )
        for vals, debit, credit in resolved:
            self.env["cd.account.journal.entry.line"].create(
                {
                    "entry_id": entry.id,
                    "account_id": vals["account_id"],
                    "debit": debit,
                    "credit": credit,
                    "source_model": vals.get("source_model", False),
                    "source_record_id": vals.get("source_record_id", False),
                    "tax_tag_ids": [Command.set(vals.get("tax_tag_ids", []))],
                }
            )
        self.unlink()
        return entry

    @api.model
    def _ledger_amounts(self, debit, credit, currency, ledger_currency):
        """`(debit, credit)` converted to `ledger_currency` at today's
        rate, unchanged if `currency` already is `ledger_currency`.
        """
        if currency == ledger_currency:
            return debit, credit
        company = self.env.company
        debit = (
            _convert_to_ledger_amount(debit, currency, ledger_currency, company)
            if debit
            else 0
        )
        credit = (
            _convert_to_ledger_amount(credit, currency, ledger_currency, company)
            if credit
            else 0
        )
        return debit, credit
