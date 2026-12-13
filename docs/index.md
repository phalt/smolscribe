# smolscribe

Tiny TUI transcriber that writes templated notes from speech.

smolscribe records both sides of a meeting on an Apple Silicon Mac: your microphone and the call audio. You add notes while it records. After the meeting, it transcribes the audio on your Mac, puts your notes at the right points in the transcript, and writes a Markdown note into your Obsidian vault from a template.

!!! warning "Pre-alpha"
    Nothing records yet. Follow progress in the [build plan](https://github.com/phalt/smolscribe/blob/main/spec/plan.md).

## Install

smolscribe is not on PyPI yet. Install it from GitHub with `uv`:

```sh
uv tool install git+https://github.com/phalt/smolscribe
smolscribe --version
```
