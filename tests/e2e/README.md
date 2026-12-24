# Real-app tests

These tests start the real `smolscribe` command in a pseudo-terminal. They use the real backend and a real home
folder. They read the screen that the terminal shows, not the state of the widgets.

The other TUI tests use a fake backend and short default values. Those tests did not find a settings row that was
blank for a long path in a real config (PR 36). These tests find that type of problem.

## How a journey works

1. The test runs the keys in process, with the same home folder and terminal size. It records each `Field` row:
   the label, the value, and the screen position.
2. The test runs the same keys in the real command in a terminal.
3. The test compares the two. A row that should show a value and shows nothing fails. A row that shows a
   different value fails. A value cut short with `…` passes.

## Files

- `homes/clean/`: an empty home folder, as on a new Mac.
- `homes/lived-in/`: Paul's real config from 2026-12-14, with real-length paths, a vault, a template folder, a
  changed prompt and a session. Add new real-world state here.
- `test_real_app.py`: the journeys. `SCREENS` lists each screen and the keys that reach it.
- `terminal.py`: the pseudo-terminal and a screen grid.
- `drive.py`: drives the app by hand and prints each screen.

## Commands

- `make e2e` runs these tests. `make test`, `make check-slow` and `make check` run them too. CI does not run them. The pre-push hook runs `make check`.
- `make e2e-mine` also runs them with a copy of `~/.config/smolscribe`. Your own files do not change.
- `uv run python -m tests.e2e.drive --home lived-in --size 100x30 c down` prints each screen.

## Rules

- A new screen goes in `SCREENS`, with the keys that reach it. If those keys cannot reach it, write the name of the test that
  shows it. `test_every_screen_has_a_journey` fails when a screen or that test is missing.
- A new config key gets a real value in `homes/lived-in/`. Use real lengths: paths in the home folder, nested
  vault folders, long names. Short default values hide layout problems.
- For a bug that Paul sees on his Mac, first copy his state into a home here and make a test fail.
