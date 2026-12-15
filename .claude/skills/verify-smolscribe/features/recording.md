# Recording

## Sub-features

Meeting (`m`, with consent) and voice note (`v`), notes, bookmarks, speaker marks, pause, stop, Smol, live text.

## How to get to it (user POV)

Press `m` or `v` on the start screen.

## Driving it with tests.e2e.drive

Only the consent and ready screens run without a microphone:

    uv run python -m tests.e2e.drive --home lived-in m
    uv run python -m tests.e2e.drive --home lived-in m y y

Proof: the top bar shows `smolscribe · Meeting` and `consent`, then `ready` and `Ready?`. `Enter` on the ready
screen starts the recording, so it needs the Mac.

## Gotchas

- Recording needs a microphone and, for meetings, System Audio Recording permission. Cloud containers and CI have
  neither. Write the Mac steps in the PR for Paul.
