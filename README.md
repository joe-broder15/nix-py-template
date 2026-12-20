# nix-py-template

Python package template built with Nix, uv, and uv2nix

## Develop

```sh
nix develop
```

That shell is built from `uv.lock`, including the dev group, and puts `nix-py-template`, `ruff`, and `pytest` on `PATH`. Edits to the source tree are picked up without a rebuild.

```sh
ruff check
ruff format
pytest
nix-py-template
nix-py-template --name Ada --verbose
python -m nix_py_template --help
```

`uv add` and `uv lock` change dependencies. Enter the shell again after that so Nix rebuilds the environment.

## Run

```sh
nix run
nix run . -- --name Ada --verbose
```

`nix build` and `nix run` install the locked runtime dependencies with uv2nix.

The CLI greets `--name` (default `world`), accepts `--verbose`, and supports `--help` and `--version`. The same entrypoint runs as the `nix-py-template` console script, as `python -m nix_py_template`, and as `python src/nix_py_template/cli.py`.

## Check

```sh
python3 scripts/check-feature-map.py
nix flake check
```

`nix flake check` runs `ruff`, `pytest`, and the package build.

## Renaming the template

Replace `nix-py-template` and `nix_py_template` with the new distribution and package names in these places:

- `pyproject.toml`: `[project] name`, `[project] description`, and `[project.scripts]`
- `src/nix_py_template/`: rename the directory, then update `src/nix_py_template/__init__.py`, `src/nix_py_template/__main__.py`, and `src/nix_py_template/cli.py`
- `tests/test_cli.py`: package import, module invocation, and expected CLI output
- `flake.nix`: `description`, virtualenv names, `pythonSet."nix-py-template"`, and `apps.default` program path
- `README.md` and `AGENTS.md`
- `FEATURE_MAP.md`: run the `autodoc` agent, then `python3 scripts/check-feature-map.py`

After renaming, run `uv lock` and enter `nix develop` again so Nix rebuilds the environment.
