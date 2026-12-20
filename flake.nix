{
  description = "Python package template built with Nix, uv, and uv2nix";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

    pyproject-nix = {
      url = "github:pyproject-nix/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    uv2nix = {
      url = "github:pyproject-nix/uv2nix";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    pyproject-build-systems = {
      url = "github:pyproject-nix/build-system-pkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.uv2nix.follows = "uv2nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      pyproject-nix,
      uv2nix,
      pyproject-build-systems,
      ...
    }:
    let
      inherit (nixpkgs) lib;
      forAllSystems = lib.genAttrs lib.systems.flakeExposed;

      workspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = ./.; };

      overlay = workspace.mkPyprojectOverlay {
        sourcePreference = "wheel";
      };

      # Points editable installs at the working tree. REPO_ROOT is set in the dev shell.
      editableOverlay = workspace.mkEditablePyprojectOverlay {
        root = "$REPO_ROOT";
      };

      pythonSets = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          interpreters = pyproject-nix.lib.util.filterPythonInterpreters {
            inherit (workspace) requires-python;
            inherit (pkgs) pythonInterpreters;
          };
          python = lib.last (lib.sort (a: b: lib.versionOlder a.version b.version) interpreters);
        in
        (pkgs.callPackage pyproject-nix.build.packages { inherit python; }).overrideScope (
          lib.composeManyExtensions [
            pyproject-build-systems.overlays.wheel
            overlay
          ]
        )
      );

    in
    {
      packages = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          pythonSet = pythonSets.${system};
          inherit (pkgs.callPackages pyproject-nix.build.util { }) mkApplication;
        in
        {
          default = mkApplication {
            venv = pythonSet.mkVirtualEnv "nix-py-template-env" workspace.deps.default;
            package = pythonSet."nix-py-template";
          };
        }
      );

      apps = forAllSystems (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.default}/bin/nix-py-template";
          meta.description = "Python package template built with Nix, uv, and uv2nix";
        };
      });

      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          pythonSet = pythonSets.${system}.overrideScope editableOverlay;
          # Runtime deps plus the dev group, so ruff and pytest are on PATH.
          virtualenv = pythonSet.mkVirtualEnv "nix-py-template-dev" workspace.deps.all;
          libPath = lib.makeLibraryPath [
            pkgs.stdenv.cc.cc.lib
            pkgs.zlib
          ];
        in
        {
          default = pkgs.mkShell {
            packages = [
              virtualenv
              pkgs.uv
            ];
            env =
              {
                # uv still edits pyproject.toml and uv.lock. The shell environment
                # is the virtualenv Nix built from that lock.
                UV_NO_SYNC = "1";
                UV_PYTHON = pythonSet.python.interpreter;
                UV_PYTHON_DOWNLOADS = "never";
              }
              // lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
                NIX_LD = pkgs.stdenv.cc.bintools.dynamicLinker;
                NIX_LD_LIBRARY_PATH = libPath;
              };
            shellHook = ''
              unset PYTHONPATH
              export REPO_ROOT=$(git rev-parse --show-toplevel)
            '';
          };
        }
      );

      checks = forAllSystems (
        system:
        let
          venv = pythonSets.${system}.mkVirtualEnv "nix-py-template-check" workspace.deps.all;
        in
        {
          # uv2nix already rewrites the ruff wheel's dynamic linker. The cache
          # dir has to be writable because the sources live in the Nix store.
          ruff = nixpkgs.legacyPackages.${system}.runCommand "nix-py-template-ruff" { } ''
            export RUFF_CACHE_DIR=$TMPDIR/ruff-cache
            cd ${./.}
            ${venv}/bin/ruff check
            ${venv}/bin/ruff format --check
            touch $out
          '';

          pytest = nixpkgs.legacyPackages.${system}.runCommand "nix-py-template-pytest" { } ''
            export PYTEST_ADDOPTS="-p no:cacheprovider"
            cd ${./.}
            ${venv}/bin/pytest
            touch $out
          '';
        }
      );
    };
}
