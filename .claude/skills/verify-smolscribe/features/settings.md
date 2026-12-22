# Settings

## Sub-features

General, Capture, Transcription, Summary, Profiles, Templates, Dictionary, Prompt and Mascot sections. Each row shows a
label and a value. `Enter` changes a value. `ctrl+s` saves. `Esc` goes back and asks to discard changes.

## How to get to it (user POV)

Press `c` on the start screen.

## Driving it with tests.e2e.drive

    uv run python -m tests.e2e.drive --home lived-in --size 80x24 c down down down down down down down

`down` moves through the sections. `right` moves into the rows of a section. `enter` changes the row.
Proof: each row shows its value. Compare with `tests/e2e/homes/lived-in/.config/smolscribe/config.toml`.

## Gotchas

- A row is one line high. A long value (a path) must end with `…`, not go blank.
- The section list has focus first. `down` moves the section, not the row, until you press `right`.
- Mascot > Item lists the items in `smol-finds.jsonl` in the sessions folder. The `lived-in` home has two of them, so
  the picker title is `Item  2/10`. To see a find, use `test_smol_finds_an_item_and_wears_it`: it changes the raw
  words of the session until they give an item.
- The lived-in home uses a theme file, `.config/smolscribe/themes/gruvbox-dark-hard-contrast.toml`. Break a colour in a
  copy to see the error at start and in the theme list.
