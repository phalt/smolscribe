# Review

## Sub-features

Edit, label, notes, delete and undo, and the "Add to dictionary?" list after an edit (D55).

## How to get to it (user POV)

Press `l` on the start screen, then `Enter` on `Sprint planning: Kraken`.

## Driving it with tests.e2e.drive

    uv run python -m tests.e2e.drive --home lived-in --size 100x30 l enter down down down down down down \
        enter ctrl+a ctrl+k "Show the zoetty clip in the demo." enter enter

Proof: after the edit, the list shows `zo etty = zoetty` with `Space: pick   e: edit   Enter: add   Esc: skip`. After the
second `enter`, the message says `Added zo etty = zoetty, 1 more line fixed`, and the next line reads
`The zoetty docs need it too.`

## Gotchas

- The `lived-in` session opens without audio, so review works here. Re-run (`r`) needs a model.
- The message wraps at 80 columns.
