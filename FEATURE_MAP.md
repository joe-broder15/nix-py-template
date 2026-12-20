# Feature map

## Invariants

- Build with `flake.nix` from `uv.lock` using the `uv2nix` overlay declared there.
- Declare project metadata and the `nix-py-template` CLI in `pyproject.toml`.
- Keep lint and tests in `flake.nix` as `checks.ruff` and `checks.pytest`.
- Read `FEATURE_MAP.md` first and maintain it via `.claude/agents/autodoc.md` and `scripts/check-feature-map.py`.
- Run the feature-map check and the flake check in `.github/workflows/ci.yml`.

## Wiring

| Output | Source | Imports |
| --- | --- | --- |
| `packages.default` | `flake.nix` | none |
| `apps.default` | `flake.nix` | none |
| `devShells.default` | `flake.nix` | none |
| `checks.ruff` | `flake.nix` | none |
| `checks.pytest` | `flake.nix` | none |
| `nix-py-template` | `src/nix_py_template/cli.py` | none |

- `src/nix_py_template/__main__.py` imports `src/nix_py_template/cli.py`

## Feature index

| Feature | Files | Anchor |
| --- | --- | --- |
| Agent guide | `AGENTS.md` | `FEATURE_MAP.md` |
| Autodoc | `.claude/agents/autodoc.md` | `autodoc` |
| CI | `.github/workflows/ci.yml` | `check-feature-map` |
| CLI | `src/nix_py_template/cli.py` | `build_parser` |
| Claude pointer | `CLAUDE.md` | `AGENTS.md` |
| Direnv | `.envrc` | `flake` |
| Feature map | `FEATURE_MAP.md` | `Invariants` |
| Feature map check | `scripts/check-feature-map.py` | `FEATURE_MAP.md` |
| Flake | `flake.nix` | `uv2nix` |
| Git ignore | `.gitignore` | `ruff_cache` |
| Module runner | `src/nix_py_template/__main__.py` | `main` |
| Package | `src/nix_py_template/__init__.py` | `template` |
| Project metadata | `pyproject.toml` | `nix-py-template` |
| Tests | `tests/test_cli.py` | `test_main_default_greeting` |

## Where to change X

| Task | Edit | Also touch |
| --- | --- | --- |
| Add a dependency | `pyproject.toml` | `uv.lock` |
| Add a source module | `src/nix_py_template/__init__.py` | `src/nix_py_template/cli.py` |
| Add a test | `tests/test_cli.py` | `pyproject.toml` |
| Agent guide | `AGENTS.md` | `CLAUDE.md` |
| Autodoc agent | `.claude/agents/autodoc.md` | `scripts/check-feature-map.py` |
| CI workflow | `.github/workflows/ci.yml` | `scripts/check-feature-map.py` |
| CLI entrypoint | `src/nix_py_template/cli.py` | `pyproject.toml` |
| Direnv | `.envrc` | `flake.nix` |
| Feature map | `FEATURE_MAP.md` | `.claude/agents/autodoc.md` |
| Flake outputs | `flake.nix` | `pyproject.toml` |
| Git ignore | `.gitignore` | `AGENTS.md` |
| Lint rules | `pyproject.toml` | `flake.nix` |
| Module runner | `src/nix_py_template/__main__.py` | `src/nix_py_template/cli.py` |
| Package docstring | `src/nix_py_template/__init__.py` | `pyproject.toml` |
| Python pin | `.python-version` | `pyproject.toml` |
| Rename the template | `pyproject.toml` | `README.md` |
| Repo overview | `README.md` | `AGENTS.md` |
| Test suite | `tests/test_cli.py` | `flake.nix` |
