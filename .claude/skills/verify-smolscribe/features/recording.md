# Recording

## Sub-features

Meeting (`m`, with consent) and voice note (`v`), notes, bookmarks, speaker marks, pause, stop, Mochi, live text.

## How to get to it (user POV)

Press `m` or `v` on the start screen.

## Driving it with tests.e2e.drive

Only the consent screen runs without a microphone:

    uv run python -m tests.e2e.drive --home lived-in m

Proof: the top bar shows `smolscribe · Meeting` and `consent`.

## Gotchas

- Recording needs a microphone and, for meetings, System Audio Recording permission. Cloud containers and CI have
  neither. Write the Mac steps in the PR for Paul.
