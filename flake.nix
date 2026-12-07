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
              args = [
                "--write"
                "--list-different"
                "--ignore-unknown"
              ];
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
