"""Sale orders for the Craydoo suite.

TODO: improve this docstring.
"""

{
    "name": "Craydoo Sale",
    "version": "20.0.1.0.0",
    "summary": "Sale orders for the Craydoo suite",
    "category": "Sales",
    "author": "Craydoo",
    "license": "LGPL-3",
    "depends": ["base", "craydoo_account", "craydoo_product"],
    "data": [
        "security/sale_security.xml",
        "security/ir.access.csv",
        "views/sale_order_views.xml",
    ],
}
