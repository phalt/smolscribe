# Privacy

smolscribe runs on your computer. It sends no audio, transcript or notes to a cloud service. It needs no account and sends no telemetry.

## What smolscribe connects to

| Connection | When | What it sends |
| --- | --- | --- |
| Hugging Face | Only when you download a speech model. | A request for the model files. |
| Ollama at `llm.base_url` | Only when the summary is on, when `smolscribe doctor` checks Ollama, when you open the Ollama model list in Settings, and on the Ask screen. | The transcript and your notes, for a summary. The notes in your profile folders and your question, for [Ask your notes](ask.md). |
| PyPI, through uv | Only when you run `smolscribe upgrade`. | A request for the newest smolscribe package. |

smolscribe makes no other connections.

### Hugging Face

During a session, smolscribe sets `HF_HUB_OFFLINE=1`, so recording and processing do not connect to Hugging Face. A model download runs in a separate process that turns offline mode off for that process only. If you set `HF_HUB_OFFLINE` in your shell, smolscribe uses your value. See [Process a session](processing.md#before-you-process).

### Ollama

The default `llm.base_url` is `http://localhost:11434`, so the transcript stays on your computer. If you set an address on a different computer, smolscribe sends the transcript to that computer. smolscribe never sends the request through a proxy, also when your shell sets `HTTP_PROXY`. The summary is off by default. See [Summarise a session](summary.md).

## What smolscribe keeps

smolscribe keeps each session in `~/.local/share/smolscribe/sessions/`: the audio, your notes, the transcript and the summary. All the files are plain text or WAV. See [Session files](session-files.md).

smolscribe deletes the audio of a transcribed session after `general.audio_retention_days`, unless you keep it. It never deletes a text file. See [Audio retention](sessions.md#audio-retention).

The note goes into your Obsidian vault. smolscribe never replaces a file in your vault.

## Consent

Before a meeting records, smolscribe asks two questions:

1. Do all participants in this meeting consent to being recorded?
2. Do you have the right to record this session, under your workplace policy and the law?

If you answer no to a question, smolscribe records nothing. In the app, the recording starts only when you press `Enter` on the ready screen. smolscribe writes the time of your answers to `meta.toml`, and the note shows it. A voice note records only you, so it asks no questions.

In the app, `general.require_consent = false` turns the questions off. `smolscribe record` always asks them. You are responsible for the consent of each person that you record.
