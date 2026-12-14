# Templates

## Sub-features

The templates folder row, the count of templates, the templates screen with a preview, append preview (`a`),
write a sample note (`w`), and seed (`s`).

## How to get to it (user POV)

Start screen `c`, then the Templates section, then `right`, then the Templates row (under Folder and Seed), then `Enter`.

## Driving it with tests.e2e.drive

    uv run python -m tests.e2e.drive --home lived-in c down down down down down right down down enter

Proof: the top bar shows `smolscribe · Templates`, and the list shows `one-on-one.md.j2` and
`default.md.j2  built-in`.

## Gotchas

- In `lived-in`, the templates folder is `~/Documents/main/templates/transcriptions`, in the vault.
- `w` writes a new file in the copied vault. Read it from the copied home before the run ends.
