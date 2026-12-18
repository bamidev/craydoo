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

    def test_action_post_creates_transfer(self):
        """Posting a draft creates and posts the matching transfer, then
        deletes the draft.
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
        transfer = invoice.transfer_id
        self.assertTrue(transfer)
        self.assertEqual(transfer.debit_account_id, self.debit_account)
        self.assertEqual(transfer.credit_account_id, self.credit_account)
        self.assertEqual(transfer.posted_id.amount, invoice.amount_total)

        with self.assertRaises(UserError):
            transfer.write({"date": "2020-01-02"})
        with self.assertRaises(UserError):
            transfer.unlink()

    def test_action_post_splits_tax_across_allocations(self):
        """Posting splits the invoice total into separate revenue and tax
        transfer legs.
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

        # transfer_id is the *last* linked transfer - here, the tax leg.
        tax_transfer = invoice.transfer_id
        self.assertTrue(tax_transfer.backward_link_id)
        self.assertEqual(tax_transfer.debit_account_id, self.debit_account)
        self.assertEqual(tax_transfer.credit_account_id, vat_account)
        self.assertEqual(tax_transfer.posted_id.amount, 2100)

        # transfer_ids (transfer_id.linked_ids) finds the rest of the chain.
        self.assertEqual(invoice.transfer_ids, tax_transfer.linked_ids)
        revenue_transfer = invoice.transfer_ids
        self.assertFalse(revenue_transfer.backward_link_id)
        self.assertEqual(revenue_transfer.debit_account_id, self.debit_account)
        self.assertEqual(revenue_transfer.credit_account_id, self.credit_account)
        self.assertEqual(revenue_transfer.posted_id.amount, 10000)

    def test_action_post_keeps_invoice_lines_separate(self):
        """Two lines sharing the same account still post as two separate
        transfers, not merged into one.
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

        revenue_transfers = invoice.transfer_ids | invoice.transfer_id
        self.assertEqual(len(revenue_transfers), 2)
        self.assertEqual(
            sorted(revenue_transfers.posted_id.mapped("amount")), [5000, 10000]
        )

    def test_action_post_sets_tax_tag_ids_from_allocation(self):
        """A tax leg's posted amount carries its allocation line's own
        tag_ids, for the VAT report to group by later.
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

        tax_transfer = invoice.transfer_id
        self.assertEqual(tax_transfer.posted_id.tax_tag_ids, tag)

        revenue_transfer = invoice.transfer_ids
        self.assertFalse(revenue_transfer.posted_id.tax_tag_ids)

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
