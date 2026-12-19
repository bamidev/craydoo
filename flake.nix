{
  description = "Craydoo";

  inputs = {
    flake-utils.url = "github:numtide/flake-utils";
    git-hooks.url = "github:cachix/git-hooks.nix";
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";
  };

  outputs =
    {
      self,
      flake-utils,
      git-hooks,
      nixpkgs,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = nixpkgs.legacyPackages.${system};

        # Odoo as a Python package as a Nix derivation
        odoo = pkgs.python3.pkgs.buildPythonPackage {
          pname = "odoo";
          version = "20.0-fcffdab9";
          format = "other";

          src = pkgs.fetchFromGitHub {
            owner = "odoo";
            repo = "odoo";
            rev = "fcffdab9089a31e8a00e5662e1d138eb6f5339a5";
            hash = "sha256-Zw/TuhZHbLBtPVlrSBMj0h8birbBdVS+pvnYKg4+StA=";
          };

          dontBuild = true;
          doCheck = false;

          installPhase = ''
            mkdir -p $out/${pkgs.python3.sitePackages}
            cp -r odoo $out/${pkgs.python3.sitePackages}/
          '';

          meta = {
            description = "Open Source ERP and CRM (source tree only, for static analysis)";
            homepage = "https://www.odoo.com/";
            license = pkgs.lib.licenses.lgpl3Only;
          };
        };

        pythonInterpreterPackage = pkgs.python3.withPackages (ps: [
          ps.pylint
          ps.pylint-odoo
          odoo
        ]);

        # @prettier/plugin-xml (+ its dependency tree), vendored via a local
        # package.json/package-lock.json, so the Nix-built prettier binary
        # can load it by path instead of needing an npm install in the repo.
        prettierPluginXml = pkgs.buildNpmPackage {
          pname = "prettier-plugin-xml";
          version = "1.0.0";
          src = ./.nix/prettier-plugin-xml;
          npmDepsHash = "sha256-zg6z3UhmjgLZ2hNCHmGbM+MbwBc8ea3+Er0wQYPLww8=";
          dontNpmBuild = true;
          installPhase = ''
            mkdir -p $out
            cp -r node_modules $out/
          '';
        };
      in
      {
        checks.pre-commit-check = git-hooks.lib.${system}.run {
          src = ./.;
          hooks = {
            black = {
              enable = true;
              args = [
                "--line-length"
                "88"
              ];
            };
            eslint = {
              enable = true;
              args = [
                "--color"
                "--fix"
              ];
            };
            nixfmt.enable = true;
            prettier = {
              enable = true;
              settings.plugins = [
                "${prettierPluginXml}/node_modules/@prettier/plugin-xml/src/plugin.js"
              ];
              args = [
                "--write"
                "--list-different"
                "--ignore-unknown"
              ];
            };
            pylint = {
              enable = true;
              package = pythonInterpreterPackage;
              args = [ "--load-plugins=pylint_odoo" ];
              require_serial = true;
            };
          };
        };

        devShells.default = pkgs.mkShell {
          packages = with pkgs; [
            black
          ];
        };

        formatter = self.checks.${system}.pre-commit-check.formatter;
      }
    );
}
