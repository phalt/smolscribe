---
name: verify-smolscribe
description: Drive the real smolscribe TUI and CLI the way Paul does, with a lived-in home folder, and capture the screen as proof. Use before you say a TUI or CLI change works, when Paul reports something he sees on his Mac, or when a fake-backend test passes but the feature may not show.
---

# Verify smolscribe

Fake-backend tests and the docs screenshots read widget state with short default values. They do not prove that
Paul sees a feature. PR 36 passed all of them, and its settings row was blank with Paul's real config. This skill
drives the real `smolscribe` command in a terminal and reads the screen.

## Launch

1. `make install` once. The command under test is `.venv/bin/smolscribe`, the same one `uv run smolscribe` starts.
2. Each drive starts its own app in its own pseudo-terminal, with a copy of a home folder in `/tmp/home-*`.
   There is no server to keep running. Two drives can run side by side.

Home folders (`--home`):

- `lived-in`: Paul's real config with real-length paths, a vault, a template folder, a changed prompt and a session.
  Use it by default.
- `clean`: an empty home, as on a new Mac.
- A path such as `~/.config/smolscribe`: a copy of that config folder. The original does not change.

## Doctor

Run `uv run pytest -q tests/e2e -k "checkout or help"`. It proves that `smolscribe` imports this checkout and that
`--help` lists every command. If it fails, run `uv sync` and stop until it passes.

## Drive

    uv run python -m tests.e2e.drive --home lived-in --size 100x30 c down down down down down

Each argument is one key or text to type. Keys: `enter`, `escape`, `up`, `down`, `left`, `right`, `tab`,
`ctrl+s`, `ctrl+q`, or a character. The helper waits for the start screen, presses each key, and prints the screen
after each one. Use the key hints on the screen as the handles: they are stable, and positions are not.

Drive at 80x24 and at 100x30 at least. Many layout bugs show at one size only.

For an automated check, add a `Step` to `SCREENS` in `tests/e2e/test_real_app.py`. The test then compares each
settings-style row with what the app meant to draw. See `tests/e2e/README.md`.

## Evidence

- The helper writes one text file for each step to `/tmp/smolscribe-verify/` (change it with `--out`). The files
  stay after cleanup.
- Proof shows the action and the result: the screen before and after the key, not only the last screen.
- Check side effects as well as the screen. For a write, list the file in the copied home before cleanup, or
  run the CLI command that reads it.
- Put the screen text for the changed feature in the PR body.

## Recording, processing and wrap-up

A cloud session has no sound card, but it can run these screens. `make test-linux` starts a private PulseAudio server,
plays a call and runs the real speech model. `tests/linux/test_real_app.py` drives the real app through a whole
meeting, from the start screen to the note. For a change to these screens, add the new keys and screen text to that
test, then run:

    make linux-setup
    uv run pytest -q -x tests/linux/test_real_app.py

## Mac-only steps

Linux cannot check the macOS permissions, the Core Audio tap, the MLX model or real audio devices. For a change to
those, write the exact steps in the PR for Paul:

1. `make e2e-mine` on the Mac.
2. `uv run smolscribe`, then the keys to reach the change, and what he must see.

## Cleanup

The helper deletes its copied home when it stops, and it quits the app with `ctrl+q`. It never touches
`~/.config/smolscribe` or the vault. If a run stops early, remove only the `/tmp/home-*` folders that run made.
Keep `/tmp/smolscribe-verify/`.

## Feature map

`features/README.md` lists the features and how to drive each one. Update it when you add a screen or a key.
