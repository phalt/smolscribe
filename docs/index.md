<div class="ss-hero" markdown>

![](assets/smol-write.svg){ .ss-smol }

# smolscribe

Meetings in. Markdown out.
{ .ss-lede }

[Install](install.md){ .md-button .md-button--primary }
[Quick start](quickstart.md){ .md-button }
[Config reference](config-reference.md){ .md-button }

</div>

smolscribe is a tiny terminal app that records your meetings and writes Markdown notes. It records your microphone and the call, and you add notes while it records. When you stop, it transcribes the audio on your computer. Then it puts your notes in the correct places in the transcript, and writes the result to your Obsidian vault.

![The recording screen with live text, notes and sound meters](screens/05-meeting.svg)

Your audio never leaves your computer. There is no account and no telemetry. [Privacy](privacy.md) lists the few connections that smolscribe makes.

smolscribe runs on Macs with Apple silicon. It also runs on [Linux](linux.md), but Linux support is alpha.

## What it does

- Records meetings. It can also record voice notes with only your microphone.
- Shows live text while people talk.
- Adds notes, bookmarks and speaker names with one key.
- Lets you correct the transcript before it writes the note.
- Corrects names with your own [dictionary](notes.md#dictionary).
- Writes the note from [a template you can change](templates.md).
- Adds a [summary](summary.md), or [answers questions about old notes](ask.md), if you use a local Ollama model.

smolscribe keeps each session on your disk as plain text and WAV files. You can open them without smolscribe.

To start, [install smolscribe](install.md). Then follow the [quick start](quickstart.md).
