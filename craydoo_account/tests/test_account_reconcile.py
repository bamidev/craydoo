"""Tests for `cd.account.reconcile`/`cd.account.reconcile.part`.

TODO: improve this docstring.
"""

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAccountReconcile(TransactionCase):
    """Tests for `cd.account.reconcile`/`cd.account.reconcile.part`.

    TODO: improve this docstring.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ledger = cls.env["cd.account.ledger"].create({"name": "Test Ledger"})
        cls.receivable = cls.env["cd.account.account"].create(
            {
                "name": "Receivable",
                "code": "1100",
                "ledger_id": ledger.id,
                "allow_reconciles": True,
            }
        )
        cls.revenue = cls.env["cd.account.account"].create(
            {
                "name": "Revenue",
                "code": "8000",
                "ledger_id": ledger.id,
            }
        )
        cls.bank = cls.env["cd.account.account"].create(
            {
                "name": "Bank",
                "code": "1000",
                "ledger_id": ledger.id,
            }
        )
        cls.ledger = ledger
        cls.journal = cls.env["cd.account.journal"].create(
            {"name": "Test Journal", "code": "TJ", "ledger_id": ledger.id}
        )

    def _post(self, debit_account, credit_account, amount):
        """Posts one journal entry (debit `debit_account`, credit
        `credit_account`, for `amount`) and returns its debit line.
        """
        draft = self.env["cd.account.journal.entry.draft"].create(
            {
                "date": "2020-01-01",
                "ledger_id": self.ledger.id,
                "type": "invoice",
                "journal_id": self.journal.id,
            }
        )
        entry = draft.action_post(
            [
                {
                    "account_id": debit_account.id,
                    "currency_id": self.ledger.currency_id.id,
                    "debit": amount,
                    "credit": 0,
                },
                {
                    "account_id": credit_account.id,
                    "currency_id": self.ledger.currency_id.id,
                    "debit": 0,
                    "credit": amount,
                },
            ]
        )
        debit_line = entry.line_ids.filtered(lambda line: line.debit)
        credit_line = entry.line_ids.filtered(lambda line: line.credit)
        return debit_line, credit_line

    def test_part_requires_allow_reconciles(self):
        """Creating a part on an account that doesn't allow reconciliation
        raises.
        """
        invoice_debit, _invoice_credit = self._post(self.receivable, self.revenue, 1000)
        _payment_debit, payment_credit = self._post(self.bank, self.receivable, 1000)
        with self.assertRaises(ValidationError):
            self.env["cd.account.reconcile.part"].create(
                {
                    "account_id": self.revenue.id,
                    "debit_line_id": invoice_debit.id,
                    "credit_line_id": payment_credit.id,
                    "amount": 1000,
                }
            )

    def test_part_requires_matching_debit_side(self):
        """Creating a part whose debit line doesn't actually debit the
        given account raises.
        """
        _invoice_debit, invoice_credit = self._post(self.receivable, self.revenue, 1000)
        other_debit, _other_credit = self._post(self.receivable, self.revenue, 500)
        with self.assertRaises(ValidationError):
            self.env["cd.account.reconcile.part"].create(
                {
                    "account_id": self.receivable.id,
                    "debit_line_id": other_debit.id,
                    "credit_line_id": invoice_credit.id,
                    "amount": 500,
                }
            )
        # Also rejected when a *credit* line is passed as the debit side.
        with self.assertRaises(ValidationError):
            self.env["cd.account.reconcile.part"].create(
                {
                    "account_id": self.receivable.id,
                    "debit_line_id": invoice_credit.id,
                    "credit_line_id": other_debit.id,
                    "amount": 500,
                }
            )

    def test_residual_amount_updates_on_both_sides(self):
        """Reconciling a part reduces both lines' residual amount."""
        invoice_debit, _invoice_credit = self._post(self.receivable, self.revenue, 1000)
        _payment_debit, payment_credit = self._post(self.bank, self.receivable, 1000)
        self.assertEqual(invoice_debit.residual_amount, 1000)
        self.assertEqual(payment_credit.residual_amount, 1000)

        self.env["cd.account.reconcile.part"].create(
            {
                "account_id": self.receivable.id,
                "debit_line_id": invoice_debit.id,
                "credit_line_id": payment_credit.id,
                "amount": 1000,
            }
        )
        self.assertEqual(invoice_debit.residual_amount, 0)
        self.assertEqual(payment_credit.residual_amount, 0)

    def test_wizard_fully_settles_and_groups_into_reconcile(self):
        """Fully settling both lines groups every part of either into one
        reconcile.
        """
        invoice_debit, _invoice_credit = self._post(self.receivable, self.revenue, 1000)
        _payment_debit, payment_credit = self._post(self.bank, self.receivable, 1000)

        wizard = self.env["cd.account.reconcile.wizard"].create(
            {
                "account_id": self.receivable.id,
                "debit_line_id": invoice_debit.id,
                "credit_line_id": payment_credit.id,
                "amount": 1000,
            }
        )
        wizard.action_reconcile()

        self.assertEqual(invoice_debit.residual_amount, 0)
        self.assertEqual(payment_credit.residual_amount, 0)

        reconciles = self.env["cd.account.reconcile"].search([])
        self.assertEqual(len(reconciles), 1)
        self.assertEqual(len(reconciles.part_ids), 1)
        self.assertEqual(reconciles.part_ids.debit_line_id, invoice_debit)
        self.assertEqual(reconciles.part_ids.credit_line_id, payment_credit)

    def test_wizard_partial_match_does_not_create_reconcile(self):
        """A partial match leaves a residual amount and creates no
        reconcile.
        """
        invoice_debit, _invoice_credit = self._post(self.receivable, self.revenue, 1000)
        _payment_debit, payment_credit = self._post(self.bank, self.receivable, 600)

        wizard = self.env["cd.account.reconcile.wizard"].create(
            {
                "account_id": self.receivable.id,
                "debit_line_id": invoice_debit.id,
                "credit_line_id": payment_credit.id,
                "amount": 600,
            }
        )
        wizard.action_reconcile()

        self.assertEqual(invoice_debit.residual_amount, 400)
        self.assertEqual(payment_credit.residual_amount, 0)
        self.assertFalse(self.env["cd.account.reconcile"].search([]))

    def test_wizard_rejects_amount_above_residual(self):
        """Reconciling more than either line's residual amount raises."""
        invoice_debit, _invoice_credit = self._post(self.receivable, self.revenue, 1000)
        _payment_debit, payment_credit = self._post(self.bank, self.receivable, 600)

        wizard = self.env["cd.account.reconcile.wizard"].create(
            {
                "account_id": self.receivable.id,
                "debit_line_id": invoice_debit.id,
                "credit_line_id": payment_credit.id,
                "amount": 601,
            }
        )
        with self.assertRaises(UserError):
            wizard.action_reconcile()
