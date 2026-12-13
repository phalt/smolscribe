# smolscribe

Tiny TUI transcriber that writes templated notes from speech. Personal tool for an Apple Silicon Mac.

Read `spec/decisions.md` first, then `spec/plan.md`. `spec/handoff.md` is the original brief. Where they differ, `decisions.md` wins.

## Commands

- `make install` installs the project.
- `make check` runs ruff, ty, import-linter and pytest. Run it before every commit. CI runs the same target, and `main` needs it green.
- `make format` formats and fixes lint.
- `uv run spikes/<name>.py` runs a throwaway spike with its own inline dependencies.

## Rules

- Ask Paul before adding a dependency that the handoff or `decisions.md` does not list.
- Stored data is plain text only: JSON Lines, TOML, Markdown.
- Every pipeline stage re-runs from files in the session folder.
- Platform libraries are imported only inside their adapter module. The import-linter contract in `pyproject.toml` enforces this. When you add an adapter, add its one import to `ignore_imports` in that contract.
- No plugin system and no speculative features.
- Keep modules under about 300 lines.
- Verify every external API against current docs or source before you code against it.
- Do not write Linux adapters in v1.
- Never overwrite a file in the user's vault.
- Commits to `main` must be signed, and history stays linear.
