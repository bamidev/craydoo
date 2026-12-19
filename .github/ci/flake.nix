{
  description = "Wax environment used by CI to run craydoo's test suite.";

  inputs = {
    wax.url = "github:bamidev/wax";
    nixpkgs.follows = "wax/nixpkgs";
  };

  outputs =
    { wax, ... }:
    {
      devShells.x86_64-linux.default = wax.lib.mkOdooShell {
        system = "x86_64-linux";
        config = {
          odooVersion = "20.0";

          database = {
            allow_containerization = true;
            name = "craydoo-test";
          };

          odooConfig.options.addons_path = "wax/addons,../..";

          repos.spec.odoo = {
            url = "https://github.com/odoo/odoo.git";
          };
        };
      };
    };
}
