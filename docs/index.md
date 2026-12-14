# smolscribe

Tiny TUI transcriber that writes templated notes from speech.

smolscribe records both sides of a meeting on an Apple Silicon Mac: your microphone and the call audio. You add notes while it records. After the meeting, it transcribes the audio on your Mac, puts your notes at the correct points in the transcript, and writes a Markdown note into your Obsidian vault from a template.

![The recording screen with live text, notes and sound meters](screens/05-meeting.svg)

All the work happens on your Mac. smolscribe sends no audio and no text to a cloud service. See [Privacy](privacy.md).

## What it does

- Records a meeting or a voice note. A meeting records your microphone and the call audio. A voice note records only your microphone.
- Shows live text while it records. You add notes, bookmarks and speaker names with one key.
- Transcribes each channel with the parakeet-mlx speech model.
- Corrects names with your dictionary.
- Writes a summary with a local Ollama model, if you want one.
- Writes a new note for each session, or adds each session to one note, for example one note for each 1:1.
- Keeps each session as plain text and WAV files, so you can process it again at any time.

## Start here

1. [Install](install.md) smolscribe.
2. Follow the [Quick start](quickstart.md) to record your first meeting.
3. Read [Configuration](config.md) to set your vault, your name and your profiles.

!!! warning "Pre-alpha"
    smolscribe is not released yet. These parts are not complete:

    - The review screen, where you label speakers and correct text before you write the note.
    - The sessions screen, and automatic deletion of old audio. smolscribe keeps all audio until you delete it.
    - The settings, dictionary and prompts screens. Edit `config.toml` for now.
    - The installer and the PyPI package.

    Follow progress in the [build plan](https://github.com/phalt/smolscribe/blob/main/spec/plan.md).
