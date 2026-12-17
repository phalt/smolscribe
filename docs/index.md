<div class="ss-hero" markdown>

![](assets/smol-write.svg){ .ss-smol }

# smolscribe

Tiny TUI transcriber that writes templated notes from speech.
{ .ss-lede }

[Install](install.md){ .md-button .md-button--primary }
[Quick start](quickstart.md){ .md-button }
[Config reference](config-reference.md){ .md-button }

</div>

smolscribe records both sides of a meeting: your microphone and the call audio. It runs on a Mac with Apple silicon and on Linux x86_64. You add notes while it records. After the meeting, it transcribes the audio on your computer, puts your notes at the correct points in the transcript, and writes a Markdown note into your Obsidian vault from a template.

![The recording screen with live text, notes and sound meters](screens/05-meeting.svg)

All the work happens on your computer. smolscribe sends no audio and no text to a cloud service. See [Privacy](privacy.md).

Linux support is alpha. See [Linux](linux.md).

## What it does

- Records a meeting or a voice note. A meeting records your microphone and the call audio. A voice note records only your microphone.
- Shows live text while it records. You add notes, bookmarks and speaker names with one key.
- Transcribes each channel with the Parakeet speech model: parakeet-mlx on the Mac, ONNX Runtime on Linux.
- Lets you label speakers, correct text and move notes before it writes the note.
- Corrects names with your dictionary.
- Writes a summary with a local Ollama model, if you want one.
- Writes a new note for each session, or adds each session to one note, for example one note for each 1:1.
- Keeps each session as plain text and WAV files, so you can process it again at any time.

## Start here

1. [Install](install.md) smolscribe.
2. Follow the [Quick start](quickstart.md) to record your first meeting.
3. Read [Configuration](config.md) to set your vault, your name and your profiles.
4. Pick the colours of the app on the [Themes](themes.md) page.

!!! warning "Pre-alpha"
    smolscribe is not released yet. These parts are not complete:

    - The PyPI package. The installer needs it.
    - Linux support is alpha. See [Linux](linux.md).

    Follow progress in the [build plan](https://github.com/phalt/smolscribe/blob/main/spec/plan.md).
