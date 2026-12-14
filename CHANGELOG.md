# Change log

## 0.1.0 (unreleased)

- Project setup: `smolscribe --version`, the spec, and the build plan.
- Session store: domain types, and readers and writers for `meta.toml`, `events.jsonl` and `transcript.jsonl`. The Session files docs page describes each format.
- Notes: dictionary replacement, notes and bookmarks placed in the transcript, a Markdown note from a Jinja template with Obsidian block links, and a vault writer that never replaces a file. The Notes docs page describes each step.
- `smolscribe record`: records the microphone and the system audio into a session folder until Ctrl-C. Type a note and press Enter to save it. `/b <label>` adds a bookmark, `/s <name>` sets the speaker on the call audio, and `/p` pauses. The Record a session docs page tells you how.
- `smolscribe record --mic-only`: records a voice note from the microphone only, with no consent questions.
- `smolscribe process`: transcribes each channel of a session with parakeet-mlx, applies the dictionary, and writes `transcript.jsonl` and `note.md` in the session folder. It never downloads the model. The Process a session docs page tells you how.
- Configuration: `~/.config/smolscribe/config.toml` with the meeting and voice note profiles, user templates in `~/.config/smolscribe/templates/`, and a save that keeps comments and the last 5 backups. The library API: `smolscribe.config`, `smolscribe.Session`, `smolscribe.render` and `smolscribe.Utterance`. `record` and `process` read the sessions folder, your name, the dictionary and the model from the config. smolscribe loads the speech model with Hugging Face offline mode on. The Configuration docs page describes each setting.
- Profiles with `write = "append"` add each session to the end of one note, for example one note for each 1:1. `smolscribe.write` writes a note into the vault. smolscribe never changes text that is already in a note.
- `smolscribe summarise`: writes a summary of a processed session with a local Ollama model into `summary.md`, and the note shows it. `smolscribe process` makes the summary too when `llm.enabled` and the profile's `summary` are true. smolscribe sends `llm.num_ctx` with each request and stops if the transcript is too long, so Ollama never cuts the transcript without a message. The library API adds `smolscribe.summarise`. The Summarise a session docs page tells you how.
