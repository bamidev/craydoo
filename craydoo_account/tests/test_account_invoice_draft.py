"""Tests for `cd.account.invoice.draft`.

TODO: improve this docstring.
"""

from odoo import Command  # pylint: disable=no-name-in-module
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAccountInvoiceDraft(TransactionCase):
    """Tests for `cd.account.invoice.draft`.

    TODO: improve this docstring.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ledger = cls.env["cd.account.ledger"].create({"name": "Test Ledger"})
        cls.debit_account = cls.env["cd.account.account"].create(
            {
                "name": "Debtors",
                "code": "1100",
                "ledger_id": cls.ledger.id,
            }
        )
        cls.credit_account = cls.env["cd.account.account"].create(
            {
                "name": "Sales",
                "code": "8000",
                "ledger_id": cls.ledger.id,
            }
        )
        cls.contact = cls.env["cd.contact.person"].create(
            {"name": "Jane Doe", "receivable_account_id": cls.debit_account.id}
        )

    def test_create_auto_creates_invoice(self):
        """Creating a draft without an explicit invoice auto-creates one."""
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
            }
        )
        self.assertTrue(draft.invoice_id)

    def test_create_with_explicit_invoice(self):
        """Creating a draft with an explicit invoice keeps that invoice
        instead of creating a new one.
        """
        address = self.env["cd.account.address"].create({"name": "Jane Doe"})
        invoice = self.env["cd.account.invoice"].create(
            {"invoice_type": "sale", "billing_address_id": address.id}
        )
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_id": invoice.id,
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
            }
        )
        self.assertEqual(draft.invoice_id, invoice)
        self.assertEqual(draft.billing_partner_id, self.contact.partner_id)

    def test_action_post_requires_accounts(self):
        """Posting without a receivable account configured raises."""
        contact = self.env["cd.contact.person"].create({"name": "No Accounts"})
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": contact.partner_id.id,
            }
        )
        with self.assertRaises(UserError):
            draft.action_post()

    def test_action_post_raises_if_already_locked(self):
        """Posting a draft whose invoice is already locked raises."""
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
            }
        )
        draft.invoice_id.locked = True
        with self.assertRaises(UserError):
            draft.action_post()

    def test_action_post_creates_entry(self):
        """Posting a draft creates and posts the matching journal entry,
        then deletes the draft.
        """
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Line",
                            "amount_unit_currency": 10.0,
                            "account_id": self.credit_account.id,
                        }
                    )
                ],
            }
        )
        invoice = draft.invoice_id
        draft.action_post()

        self.assertFalse(draft.exists())
        self.assertTrue(invoice.locked)
        self.assertEqual(
            invoice.billing_address_id.name, self.contact.contact_info_id.display_name
        )
        entry = invoice.entry_id
        self.assertTrue(entry)
        debit_line = entry.line_ids.filtered(lambda line: line.debit)
        credit_line = entry.line_ids.filtered(lambda line: line.credit)
        self.assertEqual(debit_line.account_id, self.debit_account)
        self.assertEqual(credit_line.account_id, self.credit_account)
        self.assertEqual(debit_line.debit, invoice.amount_total)
        self.assertEqual(credit_line.credit, invoice.amount_total)

        with self.assertRaises(UserError):
            entry.write({"date": "2020-01-02"})
        with self.assertRaises(UserError):
            entry.unlink()

    def test_action_post_splits_tax_across_allocations(self):
        """Posting splits the invoice total into separate revenue and tax
        lines under one journal entry.
        """
        vat_account = self.env["cd.account.account"].create(
            {
                "name": "VAT Payable",
                "code": "2200",
                "ledger_id": self.ledger.id,
            }
        )
        tax = self.env["cd.account.tax"].create(
            {
                "name": "21%",
                "amount_type": "percent",
                "amount": 21.0,
                "invoice_line_ids": [
                    Command.create({"account_id": vat_account.id, "percentage": 100.0})
                ],
            }
        )
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Line",
                            "amount_unit_currency": 100.0,
                            "account_id": self.credit_account.id,
                            "tax_ids": [Command.link(tax.id)],
                        }
                    )
                ],
            }
        )
        invoice = draft.invoice_id
        draft.action_post()

        entry = invoice.entry_id
        debit_line = entry.line_ids.filtered(lambda line: line.debit)
        self.assertEqual(debit_line.account_id, self.debit_account)
        self.assertEqual(debit_line.debit, 12100)

        revenue_line = entry.line_ids.filtered(
            lambda line: line.account_id == self.credit_account
        )
        self.assertEqual(revenue_line.credit, 10000)

        tax_line = entry.line_ids.filtered(lambda line: line.account_id == vat_account)
        self.assertEqual(tax_line.credit, 2100)

    def test_action_post_keeps_invoice_lines_separate(self):
        """Two invoice lines sharing the same account still post as two
        separate journal entry lines, not merged into one.
        """
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Line 1",
                            "amount_unit_currency": 100.0,
                            "account_id": self.credit_account.id,
                        }
                    ),
                    Command.create(
                        {
                            "name": "Line 2",
                            "amount_unit_currency": 50.0,
                            "account_id": self.credit_account.id,
                        }
                    ),
                ],
            }
        )
        invoice = draft.invoice_id
        draft.action_post()

        revenue_lines = invoice.entry_id.line_ids.filtered(
            lambda line: line.account_id == self.credit_account
        )
        self.assertEqual(len(revenue_lines), 2)
        self.assertEqual(sorted(revenue_lines.mapped("credit")), [5000, 10000])

    def test_action_post_sets_tax_tag_ids_from_allocation(self):
        """A tax line carries its allocation line's own tag_ids, for the
        VAT report to group by later.
        """
        vat_account = self.env["cd.account.account"].create(
            {
                "name": "VAT Payable",
                "code": "2200",
                "ledger_id": self.ledger.id,
            }
        )
        tag = self.env["cd.account.tax.tag"].create({"name": "Box 1a"})
        tax = self.env["cd.account.tax"].create(
            {
                "name": "21%",
                "amount_type": "percent",
                "amount": 21.0,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "account_id": vat_account.id,
                            "percentage": 100.0,
                            "tag_ids": [Command.link(tag.id)],
                        }
                    )
                ],
            }
        )
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Line",
                            "amount_unit_currency": 100.0,
                            "account_id": self.credit_account.id,
                            "tax_ids": [Command.link(tax.id)],
                        }
                    )
                ],
            }
        )
        invoice = draft.invoice_id
        draft.action_post()

        entry = invoice.entry_id
        tax_line = entry.line_ids.filtered(lambda line: line.account_id == vat_account)
        self.assertEqual(tax_line.tax_tag_ids, tag)

        revenue_line = entry.line_ids.filtered(
            lambda line: line.account_id == self.credit_account
        )
        self.assertFalse(revenue_line.tax_tag_ids)

    def test_action_post_requires_tax_allocation(self):
        """Posting with a tax that has no configured allocation raises."""
        tax = self.env["cd.account.tax"].create(
            {
                "name": "21% unconfigured",
                "amount_type": "percent",
                "amount": 21.0,
            }
        )
        draft = self.env["cd.account.invoice.draft"].create(
            {
                "invoice_type": "sale",
                "billing_partner_id": self.contact.partner_id.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Line",
                            "amount_unit_currency": 100.0,
                            "account_id": self.credit_account.id,
                            "tax_ids": [Command.link(tax.id)],
                        }
                    )
                ],
            }
        )
        with self.assertRaises(UserError):
            draft.action_post()
