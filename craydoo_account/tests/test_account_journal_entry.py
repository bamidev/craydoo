"""Tests for `cd.account.journal.entry`/`.line`.

TODO: improve this docstring.
"""

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAccountJournalEntry(TransactionCase):
    """Tests for `cd.account.journal.entry`/`.line`.

    TODO: improve this docstring.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ledger = cls.env["cd.account.ledger"].create({"name": "Test Ledger"})
        cls.account_a, cls.account_b, cls.account_c = cls.env[
            "cd.account.account"
        ].create(
            [
                {"name": "A", "code": "1", "ledger_id": ledger.id},
                {"name": "B", "code": "2", "ledger_id": ledger.id},
                {"name": "C", "code": "3", "ledger_id": ledger.id},
            ]
        )
        cls.ledger = ledger
        cls.journal = cls.env["cd.account.journal"].create(
            {"name": "Test Journal", "code": "TJ", "ledger_id": ledger.id}
        )

    def _post(self, lines, date):
        """Posts one journal entry with `lines` - a list of `(account,
        debit, credit)` triples - and returns it.
        """
        draft = self.env["cd.account.journal.entry.draft"].create(
            {
                "date": date,
                "ledger_id": self.ledger.id,
                "type": "invoice",
                "journal_id": self.journal.id,
            }
        )
        line_vals_list = [
            {
                "account_id": account.id,
                "currency_id": self.ledger.currency_id.id,
                "debit": debit,
                "credit": credit,
            }
            for account, debit, credit in lines
        ]
        return draft.action_post(line_vals_list)

    def _balance(self, account, year):
        return self.env["cd.account.fiscal.year.account.balance"].search(
            [
                ("account_id", "=", account.id),
                ("fiscal_year_id.year", "=", year),
            ]
        )

    def test_totals_stay_correct_across_several_entries(self):
        """Fiscal year account balances stay correct across several
        entries, both on the balance itself and on the account's own
        aggregated totals.
        """
        # All within the same (safely past, never "current") fiscal year.
        self._post([(self.account_a, 100, 0), (self.account_b, 0, 100)], "2020-01-10")
        self._post([(self.account_b, 50, 0), (self.account_c, 0, 50)], "2020-02-10")
        self._post([(self.account_a, 30, 0), (self.account_c, 0, 30)], "2020-03-10")

        balance_a = self._balance(self.account_a, 2020)
        balance_b = self._balance(self.account_b, 2020)
        balance_c = self._balance(self.account_c, 2020)

        self.assertEqual(balance_a.debit_total, 130)
        self.assertEqual(balance_a.credit_total, 0)
        self.assertEqual(balance_a.closing_debit, 130)
        self.assertEqual(balance_a.closing_credit, 0)
        self.assertEqual(balance_a.closing_balance, -130)

        self.assertEqual(balance_b.debit_total, 50)
        self.assertEqual(balance_b.credit_total, 100)
        self.assertEqual(balance_b.closing_balance, 50)

        self.assertEqual(balance_c.debit_total, 0)
        self.assertEqual(balance_c.credit_total, 80)
        self.assertEqual(balance_c.closing_balance, 80)

        # cd.account.account totals sum/filter across its fiscal year balances.
        self.assertEqual(self.account_a.debit_total, 130)
        self.assertEqual(self.account_a.credit_total, 0)
        self.assertEqual(
            self.account_a.debit_year_total, 0
        )  # 2020 isn't the current year
        self.assertEqual(self.account_a.credit_year_total, 0)

    def test_opening_balance_carries_forward_to_next_year(self):
        """A fiscal year's opening balance equals the previous year's
        closing balance.
        """
        self._post([(self.account_a, 100, 0), (self.account_b, 0, 100)], "2020-06-01")
        self._post([(self.account_a, 40, 0), (self.account_b, 0, 40)], "2021-01-15")

        balance_2020 = self._balance(self.account_a, 2020)
        balance_2021 = self._balance(self.account_a, 2021)

        self.assertEqual(balance_2020.closing_debit, 100)
        self.assertEqual(balance_2020.closing_credit, 0)
        self.assertEqual(balance_2020.closing_balance, -100)

        # 2021 opens with exactly what 2020 closed with.
        self.assertEqual(balance_2021.opening_debit, 100)
        self.assertEqual(balance_2021.opening_credit, 0)
        self.assertEqual(balance_2021.opening_balance, -100)

        # Plus its own year's activity on top.
        self.assertEqual(balance_2021.debit_total, 40)
        self.assertEqual(balance_2021.closing_debit, 140)
        self.assertEqual(balance_2021.closing_balance, -140)

    def test_entry_and_lines_are_immutable(self):
        """A posted entry and its lines can't be written to or deleted."""
        entry = self._post(
            [(self.account_a, 10, 0), (self.account_b, 0, 10)], "2020-01-01"
        )
        with self.assertRaises(UserError):
            entry.write({"date": "2020-01-02"})
        with self.assertRaises(UserError):
            entry.unlink()

        line = entry.line_ids[0]
        with self.assertRaises(UserError):
            line.write({"debit": 999})
        with self.assertRaises(UserError):
            line.unlink()

    def test_action_post_rejects_unbalanced_lines(self):
        """Posting a draft whose lines don't balance raises, and creates
        nothing.
        """
        draft = self.env["cd.account.journal.entry.draft"].create(
            {
                "date": "2020-01-01",
                "ledger_id": self.ledger.id,
                "type": "invoice",
                "journal_id": self.journal.id,
            }
        )
        with self.assertRaises(UserError):
            draft.action_post(
                [
                    {
                        "account_id": self.account_a.id,
                        "currency_id": self.ledger.currency_id.id,
                        "debit": 100,
                        "credit": 0,
                    },
                    {
                        "account_id": self.account_b.id,
                        "currency_id": self.ledger.currency_id.id,
                        "debit": 0,
                        "credit": 90,
                    },
                ]
            )
        self.assertFalse(
            self.env["cd.account.journal.entry"].search(
                [("ledger_id", "=", self.ledger.id)]
            )
        )
