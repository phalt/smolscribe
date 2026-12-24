# Privacy

smolscribe runs on your computer. It has no account, no telemetry and no cloud service. Your audio never leaves your computer.

## What it connects to

These are the only connections that smolscribe makes:

| Connection | When | What it sends |
| --- | --- | --- |
| Hugging Face | When you download a model. | A request for the model files. |
| Ollama | When you use summaries or [Ask your notes](ask.md), when doctor checks Ollama, and when you open the list of Ollama models in Settings. | For a summary, the transcript and your notes. For Ask, your question and the notes in your profile folders. Doctor and the model list send no text. |
| PyPI, through uv | When you run `smolscribe upgrade`. | A request for the newest version. |

### Hugging Face

The model library can connect to Hugging Face to look for updates. smolscribe sets `HF_HUB_OFFLINE=1` to stop this, except when you download a model. If you set `HF_HUB_OFFLINE` in your shell, smolscribe uses your value.

### Ollama

Summaries are off by default. When you turn them on, smolscribe connects to Ollama on your own computer, at `http://localhost:11434`. If you set `llm.base_url` to a different computer, smolscribe sends your transcripts and notes to that computer. smolscribe never uses a proxy for these requests, even if you set `HTTP_PROXY`.

## What smolscribe keeps

Each session has a folder in `~/.local/share/smolscribe/sessions/` with the audio, transcript, notes and summary. See [Session files](session-files.md).

smolscribe deletes the audio of a transcribed session after 7 days, unless you keep it. It keeps the transcript until you delete it, or until the [number of days that you set](sessions.md#transcript-retention). smolscribe never replaces or deletes the note in your vault.

## Consent

Before a meeting starts, smolscribe asks two questions:

1. Do all participants in this meeting consent to being recorded?
2. Do you have the right to record this session, under your workplace policy and the law?

If you answer no to a question, smolscribe records nothing. If you answer yes to both, smolscribe writes the time of your answers to `meta.toml` and to the note.

To turn off the questions in the app, set `general.require_consent = false`. The `smolscribe record` command always asks. You are responsible for the consent of each person that you record.
