# smolscribe verification map

Read this before you drive the app. Each file is a recipe for one feature.

## Baseline

- Home `lived-in`, size 100x30, unless a recipe says otherwise.
- The app opens on the start screen: `Record`, the session totals and `Recorded time, last 7 days`.
- Every recipe starts from the start screen.

## Features

- [settings.md](settings.md): Settings screen, each section and row.
- [templates.md](templates.md): Settings › Templates, the templates list and preview.
- [sessions.md](sessions.md): the sessions list.
- [review.md](review.md): the review screen and the dictionary list after an edit.
- [ask.md](ask.md): Ask your notes (`a`), with Ollama.
- [recording.md](recording.md): a meeting from the start screen to the note, on Linux with PulseAudio.
- [models.md](models.md): the Models screen, download, delete and the model of each backend.

## Proof

- Save the screen before and after each key (the drive helper does this).
- A row with a value must show the value, or the start of it with `…`.
- Report a recipe you cannot run, with the key you pressed and the screen you got.
