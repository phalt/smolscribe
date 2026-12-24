# smolscribe

Tiny TUI transcriber that writes templated notes from speech. Personal tool for an Apple Silicon Mac.

Read `spec/decisions.md` first, then `spec/plan.md`. `spec/handoff.md` is the original brief. Where they differ, `decisions.md` wins.

## Commands

- `make install` installs the project.
- `make install` also runs `make hooks`. `make hooks` turns on the pre-push hook in `scripts/hooks/`. The SessionStart hook (`.claude/hooks/session-start.sh`) turns it on in a cloud session, and installs PulseAudio and the Linux model for `make test-linux`.
- `make check` runs `make check-fast` and `make check-slow`. `check-fast` runs ruff, ty, import-linter, a strict Zensical docs build, and the tests that do not start the app (about 20 s). `check-slow` runs the docs media check, the app tests in `tests/tui/`, the real-app tests in `tests/e2e/` and `make test-linux` (about 9 min).
- `make test-linux` records a simulated call on a private PulseAudio server with the real ONNX model (`tests/linux/`). It skips on a Mac. In a cloud session it fails when a tool or the model is missing, and it runs `scripts/linux-test-setup.sh` first to install them.
- CI runs only `make check-fast`, on Ubuntu, and `main` needs it green. The pre-push hook runs `make check`. CI does not run the slow checks (D51).
- `make format` formats and fixes lint.
- `make e2e` runs the real app in a terminal with lived-in home folders. `make e2e-mine` also uses a copy of your own config.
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
- Linux support follows D52 and section L of `spec/plan.md`. Paul cannot test on Linux. `make test-linux` (a simulated call on PulseAudio with the real model) is the gate: do not call Linux supported until it passes (D52 addendum, L6).
- Never overwrite a file in the user's vault.
- Docs are Zensical (`mkdocs.yml`, `docs/`), the same layout as Paul's rundot and zoetty repos. Keep `CHANGELOG.md` and `docs/CHANGELOG.md` the same (`make docs` checks it). A feature PR updates the docs page for that feature. The `docs` workflow fails a PR that changes `src/` but no page in `docs/`. Add the `no-docs` label only to a PR with no user-visible change.
- UI text is terse. A screen shows labels, values and key hints only: no subtitles, no explanations, no reassurance. Write "No model installed", not "The model is not on this Mac. Notes still work." Write "Paused", not "Paused. This part is off the record." Key hints use the form `Enter: save  Esc: cancel`. Explanations go in the docs or the `?` help screen. Every TUI screen change gets screenshots of the real screens for Paul to approve before it merges. Add a new screen to `SHOTS` in `tests/tui/shots.py`, run `make docs-media`, and commit `docs/screens/`. Show new CLI output with a zoetty clip in `docs/clips/`, not a hand-written code block.
- Write every docs page in Simple Technical English (ASD-STE100): short sentences, active voice, one meaning per word, no em dashes. Before you commit a new or changed docs page, apply the pstack `unslop` rules to it (`/unslop`) and run the pstack `comment-sicko` agent on the PR's changed files. Say in the PR body that both passes ran. A docs change without both passes is not done.
- Commits to `main` must be signed, and history stays linear.

## CI and the pre-push hook

CI does not run the slow checks. You run them. This rule keeps the CI minutes low (D51).

- Before every push, `make check` must pass on the commits that you push. The pre-push hook runs it. Never use `git push --no-verify`.
- `make check` records the commit that it passed on with a clean tree. The hook skips the checks for that commit, for tags and for `gh-pages`. Do not commit or edit during the run: then it records nothing.
- The hook stops when the pushed commit is not the one that you have checked out, or when there are changes or new files that are not committed.
- If `git config core.hooksPath` does not show `scripts/hooks`, run `make hooks` before you push. `make check` and `make check-fast` also do it. A cloud session that starts outside this repository does not run the SessionStart hook.
- Put the last lines of the `make check` output in the PR body. A PR without them is not ready for review.
- Do not add the slow checks, or a macOS runner, to `ci.yml`. Ask Paul first.

## Testing rules

Fake-backend tests and screenshots do not prove that a feature works for Paul. PR 36 passed every check, but its settings row was blank with Paul's real config. These rules stop that.

- Every user-visible change gets a test that reads the screen of the real app. `tests/e2e/` starts the real `smolscribe` command in a pseudo-terminal, with the real backend and a real home folder. Read `tests/e2e/README.md`.
- A new screen goes in `SCREENS` in `tests/e2e/test_real_app.py`, with the keys that reach it from the start screen. If those keys cannot reach it, write the name of the test that shows it. `test_every_screen_has_a_journey` fails when a screen or that test is missing.
- A new config key or settings row gets a realistic value in `tests/e2e/homes/lived-in/`: real-length paths in the home folder, nested vault folders, long names. Default values are short, and short values hide layout bugs.
- Test at more than one terminal size. The real-app tests use 80×24, 100×30 and 160×45.
- For a bug that Paul sees on his Mac, first copy his state (config, files) into a home in `tests/e2e/homes/` and make a test fail. Then fix the bug.
- Before you say that a TUI feature is done, run `make e2e` and drive the feature with the `verify-smolscribe` skill. Put the screen text from that run in the PR body.
- A screen that needs sound or a speech model (recording, processing) gets its test in `tests/linux/test_real_app.py`. It drives the real app through a simulated call. Linux cannot check the macOS permissions, the Core Audio tap or the MLX model. For a change to those, say in the PR which steps Paul must run on his Mac, with `make e2e-mine` and the skill's Mac steps.
