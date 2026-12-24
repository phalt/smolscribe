# Recording

## Sub-features

Meeting (`m`, with consent) and voice note (`v`), notes, bookmarks, speaker marks, mute, pause, stop, Smol, live text,
and the warning for a silent call.

## How to get to it (user POV)

Press `m` or `v` on the start screen.

## Driving it

The consent and ready screens need no sound:

    uv run python -m tests.e2e.drive --home lived-in m y y

Proof: the top bar shows `smolscribe · Meeting`, then `Ready?`.

The recording needs sound and a speech model. On Linux, `tests/linux/test_real_app.py` does all of it with keys:

    make linux-setup
    uv run pytest -q -x tests/linux/test_real_app.py

Proof: the note in the vault has the words of both sides, the typed note and the bookmark. The silent call test shows
`No system audio for 10 seconds` with the Linux fix.

## Gotchas

- The macOS permissions, the Core Audio tap and the MLX model run only on a Mac. Write those steps in the PR for Paul.
- The first start of the ONNX model takes some seconds. Wait for `◆` before you play sound.
