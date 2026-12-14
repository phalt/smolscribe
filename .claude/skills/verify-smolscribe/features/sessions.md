# Sessions

## Sub-features

The list of sessions, with process, review and delete audio.

## How to get to it (user POV)

Press `l` on the start screen.

## Driving it with tests.e2e.drive

    uv run python -m tests.e2e.drive --home lived-in l

Proof: the top bar shows `smolscribe · Sessions`, and the list shows `Sprint planning: Kraken`.

## Gotchas

- The `lived-in` session has no audio, so delete audio and process are not available. Review needs a processed
  session, so it is Mac only.
