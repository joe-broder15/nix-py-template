# nix-py-template

This repo is a Python package template built with a Nix flake, `uv`, and `uv2nix`.

Read `FEATURE_MAP.md` first. It indexes invariants, flake and CLI wiring, features, and edit targets. Maintain it by invoking the `autodoc` agent (`.claude/agents/autodoc.md`); that agent rewrites only `FEATURE_MAP.md` and checks the result with `python3 scripts/check-feature-map.py`.

## Workflow

Enter the development shell with `nix develop`. That shell is built from `uv.lock`, including the dev group, and puts `nix-py-template`, `ruff`, and `pytest` on `PATH`. Source edits are picked up without a rebuild.

Use `uv add` and `uv lock` to change dependencies, then enter the shell again so Nix rebuilds the environment. `nix build` and `nix run` install the locked runtime dependencies with `uv2nix`.

Lint with `ruff check` and `ruff format`. Run tests with `pytest`. `flake.nix` exposes those commands as `checks.ruff` and `checks.pytest`. `.github/workflows/ci.yml` runs `python3 scripts/check-feature-map.py` and then `nix flake check` on pull requests and on pushes to `main`.

## Agents

- **autodoc** (`.claude/agents/autodoc.md`) — Maintains `FEATURE_MAP.md` only. Incremental mode uses `git diff --name-status <base>...HEAD`; full reconcile rebuilds the map from the tree. It does not edit code, `README.md`, `AGENTS.md`, or `CLAUDE.md`. It verifies with `python3 scripts/check-feature-map.py`. Invoke it after changes that add, remove, rename, or repurpose a file.
