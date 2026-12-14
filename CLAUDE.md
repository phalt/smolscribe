# smolscribe

Tiny TUI transcriber that writes templated notes from speech. Personal tool for an Apple Silicon Mac.

Read `spec/decisions.md` first, then `spec/plan.md`. `spec/handoff.md` is the original brief. Where they differ, `decisions.md` wins.

## Commands

- `make install` installs the project.
- `make check` runs ruff, ty, import-linter, a strict Zensical docs build, and pytest. Run it before every commit. CI runs the same target, and `main` needs it green.
- `make format` formats and fixes lint.
- `make docs-media` makes the docs screenshots (`docs/screens/`, from `tests/tui/shots.py`) and the zoetty CLI clips (`docs/clips/`) again. `make check` fails when one is out of date.
- `make docs-serve` serves the docs locally. `make deploy-docs` pushes them to GitHub Pages with `ghp-import`.
- `PUBLISHING.md` is the release runbook and `SETUP.md` is the one-time setup runbook (domains, Pages, PyPI, Mac permissions). Run them with `rundot`. `make release` builds and publishes to PyPI. Use it only from `PUBLISHING.md`.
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
- Docs are Zensical (`mkdocs.yml`, `docs/`), the same layout as Paul's rundot and zoetty repos. Keep `CHANGELOG.md` and `docs/CHANGELOG.md` the same (`make docs` checks it). A feature PR updates the docs page for that feature. The `docs` workflow fails a PR that changes `src/` but no page in `docs/`. Add the `no-docs` label only to a PR with no user-visible change.
- UI text is terse. A screen shows labels, values and key hints only: no subtitles, no explanations, no reassurance. Write "No model installed", not "The model is not on this Mac. Notes still work." Write "Paused", not "Paused. This part is off the record." Key hints use the form `Enter: save  Esc: cancel`. Explanations go in the docs or the `?` help screen. Every TUI screen change gets screenshots of the real screens for Paul to approve before it merges. Add a new screen to `SHOTS` in `tests/tui/shots.py`, run `make docs-media`, and commit `docs/screens/`. Show new CLI output with a zoetty clip in `docs/clips/`, not a hand-written code block.
- Write every docs page in Simple Technical English (ASD-STE100): short sentences, active voice, one meaning per word, no em dashes. Before you commit a new or changed docs page, apply the pstack `unslop` rules to it (`/unslop`) and run the pstack `comment-sicko` agent on the PR's changed files. Say in the PR body that both passes ran. A docs change without both passes is not done.
- Commits to `main` must be signed, and history stays linear.
