{
  odooVersion = "20.0";

  database = {
    allow_containerization = true;
    name = "craydoo-test";
  };

  odooConfig.options = {
    addons_path = "wax/addons,.";
  };

  repos.spec.odoo = {
    url = "https://github.com/odoo/odoo.git";
  };
}
