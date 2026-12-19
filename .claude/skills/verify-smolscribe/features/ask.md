# Ask your notes

## Sub-features

Smol answers a question from the notes in the profile folders (D57): the index, the answer with `[n]` citations,
the sources, and `Enter` to open a source in Obsidian.

## How to get to it (user POV)

Press `a` on the start screen.

## Driving it with tests.e2e.drive

    uv run python -m tests.e2e.drive --home lived-in a

Proof without Ollama: the bubble shows `Ollama is not running at http://localhost:11434` and `ollama serve`.

With Ollama: start `ollama serve`, then `ollama pull embeddinggemma` and the `llm.model` of the home
(`gemma4:e4b` in `lived-in`). The `lived-in` vault has no notes in its profile folders, so copy some notes into
`Documents/main/Meetings/` of the copied home first. `drive.py` waits only 0.5 s after a key, and an answer takes
a minute or more on a CPU, so use `Terminal.wait_for("Sources", 400)` in a short script.

Proof: the top bar shows the number of notes, the bubble shows the answer with `[1]`, and `Sources` lists the
cited notes with a quote under the selected one. `notes-index.jsonl` in the sessions folder has one line per note.

## Gotchas

- Cloud containers have no Ollama. It installs from the `ollama-linux-amd64.tar.zst` release asset, and the
  archive needs `zstd` or the Python `zstandard` package to unpack.
- `Enter` on a source runs `open` or `xdg-open` with an `obsidian://` URL. Without Obsidian nothing opens.
