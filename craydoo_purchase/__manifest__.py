"""Purchase order management.

TODO: improve this docstring.
"""

{
    "name": "Craydoo Purchase",
    "version": "20.0.1.0.0",
    "summary": "Purchase orders for the Craydoo suite",
    "category": "Purchases",
    "author": "Craydoo",
    "license": "LGPL-3",
    "depends": ["base", "craydoo_account", "craydoo_product"],
    "data": [
        "security/purchase_security.xml",
        "security/ir.access.csv",
        "data/purchase_order_sequence.xml",
        "views/purchase_order_views.xml",
        "views/product_views.xml",
    ],
}
