# Session files

Every recording is a folder of plain text and audio files. The files are the source of truth: each stage reads them and writes its own output, so you can re-run any stage on an old session.

Sessions live in `~/.local/share/smolscribe/sessions/`. A folder is named by the time the session started, to the second, for example `2026-12-13_140005`. The name never changes. The title you give the session after you stop is stored in `meta.toml`, and it names the note in your vault.

```
2026-12-13_140005/
├── meta.toml           # written at consent, updated by each stage
├── mic.wav             # your microphone
├── system.wav          # the call audio
├── events.jsonl        # notes, bookmarks, speaker marks and pauses, written live
├── transcript.jsonl    # utterances, written by the process stage
└── summary.md          # optional summary, kept for re-renders
```

smolscribe checks each file when it reads it. A wrong type, a missing field or an unknown field stops with the file name, the line and the reason.

## `meta.toml`

smolscribe writes `meta.toml` when you give consent, before any audio. Later stages add their tables. Fields with no value yet are left out, because TOML has no null.

```toml
[session]
id = "2026-12-13_140005"          # the folder name
title = "Sprint planning"         # from the wizard, after stop
slug = "sprint-planning"
profile = "planning"
created = 2026-12-13T14:00:05+00:00
ended_at = 2026-12-13T15:00:17+00:00
duration_s = 3612.4

[consent]
confirmed_at = 2026-12-13T13:59:25+00:00
participants_consent = true
self_confirmed = true

[capture]
mic_device = "MacBook Pro Microphone"
system_source = "coreaudio-tap"
mic_offset_s = 0.0
system_offset_s = 0.042
system_missing = false

[asr]
backend = "parakeet-mlx"
model = "parakeet-tdt-0.6b-v3"
processed_at = 2026-12-13T15:10:00+00:00

[retention]
keep_audio = false
delete_after = 2026-12-20
```

Every date and time carries your local UTC offset, for example `+01:00` in UK summer time.

A session with no `ended_at` is **unfinished**. The recorder stopped without a clean stop, for example after a crash. Its audio and events are still valid up to the last write.

## `events.jsonl`

One JSON object per line. `t` is seconds from the start of the session.

```json
{"t": 14.32, "type": "note", "text": "Check quarterly targets"}
{"t": 52.1, "type": "bookmark", "label": "Decision on pricing"}
{"t": 96.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}
{"t": 310.55, "type": "pause", "action": "start"}
{"t": 330.9, "type": "pause", "action": "end"}
```

`channel` is `mic` or `system`. A pause stops the audio, but session time keeps running, so `t` still matches the wall clock.

smolscribe writes each event as one line and flushes it to disk at once. If the app dies while it writes, the last line can be cut short. When smolscribe reads the log, it skips a cut-short last line and keeps every line before it. A broken line anywhere else is an error.

## `transcript.jsonl`

One utterance per line, written by the process stage. Each run replaces the whole file.

```json
{"id": "u0001", "start": 14.2, "end": 17.8, "channel": "system", "speaker": null, "text": "So for Kraken we need to…", "raw": "So for crack end we need to…", "edited": false}
```

`raw` is the text before dictionary replacement, so you can see and undo each replacement. `speaker` is `null` until you label it in review. `edited` is `true` after you change the text by hand.
