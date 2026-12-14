"""Accounting for the Craydoo suite.

TODO: improve this docstring.
"""

{
    "name": "Craydoo Account",
    "version": "20.0.1.0.0",
    "summary": "Accounting for the Craydoo suite",
    "category": "Accounting",
    "author": "Craydoo",
    "license": "LGPL-3",
    "depends": ["base", "mail", "craydoo_contact"],
    "pre_init_hook": "pre_init_hook",
    "data": [
        "security/account_security.xml",
        "security/ir.access.csv",
        "data/account_ledger_data.xml",
        "data/account_invoice_sequence.xml",
        "data/account_transfer_sequence.xml",
        "data/account_partition_cron.xml",
        "views/account_invoice_views.xml",
        "views/account_tax_views.xml",
        "views/account_tax_tag_views.xml",
        "views/account_chart_wizard_views.xml",
        "views/account_ledger_views.xml",
        "views/account_account_views.xml",
        "views/account_transfer_views.xml",
        "views/account_journal_views.xml",
        "views/account_reconcile_views.xml",
        "views/res_company_views.xml",
        "views/res_config_settings_views.xml",
    ],
}
