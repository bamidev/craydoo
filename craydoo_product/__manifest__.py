"""Product catalog for the Craydoo suite.

TODO: improve this docstring.
"""

{
    "name": "Craydoo Product",
    "version": "20.0.0.0.0",
    "summary": "Product catalog for the Craydoo suite",
    "category": "Inventory",
    "author": "Craydoo",
    "license": "LGPL-3",
    "depends": ["base", "mail", "uom"],
    "data": [
        "security/ir.access.csv",
        "views/product_views.xml",
    ],
}
