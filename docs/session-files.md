# Session files

smolscribe keeps each recording in a folder of plain text and audio files. These files are the source of truth. Each stage reads them and writes its own output, so you can run a stage again on an old session.

Sessions live in `~/.local/share/smolscribe/sessions/`. smolscribe names each folder by the time the session started, to the second, for example `2026-12-13_140005`. The name never changes. You give the session a title after you stop. smolscribe stores the title in `meta.toml` and uses it to name the note in your vault.

```
2026-12-13_140005/
├── meta.toml           # written at consent, updated by each stage
├── mic.wav             # your microphone
├── system.wav          # the call audio
├── events.jsonl        # notes, bookmarks, speaker marks, pauses and mutes, written live
├── live.jsonl          # live text preview from the app, written live
├── transcript.jsonl    # utterances, written by the process stage, changed by review
├── transcript.prev.jsonl  # the reviewed transcript before the last process run
├── voices.jsonl        # the voices on the call, written by the process stage
├── annotations.jsonl   # notes and bookmarks, written by review
├── summary.md          # optional summary, kept for re-renders
├── labels.toml         # optional title and tags from Ollama
└── note.md             # the rendered note, written by the process stage
```

The sessions folder also holds `notes-index.jsonl`, the index for [Ask your notes](ask.md). It is not part of a session. You can delete it at any time.

`smol-finds.jsonl` in the same folder lists the [items](settings.md#items) that Smol found. Each line has the item, the session name and the date. If you delete this file, the list of items is empty again.

smolscribe checks each file when it reads it. If a field is missing, unknown, or has the wrong type, smolscribe stops and shows the file name, the line, and the reason.

## Disk space

The audio files use the most space. Each WAV file stores 16-bit audio at the rate of its source. One hour of mono audio at 48 kHz is about 330 MiB. One hour at 24 kHz, the AirPods microphone rate, is about 165 MiB. A one-hour session with both channels at 48 kHz uses about 660 MiB. The text files of a one-hour session use less than 1 MiB.

## `meta.toml`

smolscribe writes `meta.toml` when you give consent, before any audio. A voice note (`record --mic-only`) asks no consent questions, so its `meta.toml` has no `[consent]` table. Later stages add their tables. TOML has no null, so smolscribe leaves out a field until it has a value.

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
model = "mlx-community/parakeet-tdt-0.6b-v3"
processed_at = 2026-12-13T15:10:00+00:00

[retention]
keep_audio = false
delete_after = 2026-12-20
audio_deleted_at = 2026-12-20T09:02:11+00:00  # after smolscribe deletes the audio
note_written_at = 2026-12-13T15:12:40+00:00   # after smolscribe writes the note into the vault
transcript_deleted_at = 2027-01-12T09:02:11+00:00  # after smolscribe deletes the transcript
```

On Linux, `[capture]` has `system_source = "pulse-monitor"` and `[asr]` has `backend = "onnx-parakeet"`.

Each date and time includes your local UTC offset, for example `+01:00` in UK summer time.

`[retention]` tells smolscribe when it can delete the audio and the transcript. See [Audio retention](sessions.md#audio-retention) and [Transcript retention](sessions.md#transcript-retention).

A session with no `ended_at` is unfinished. smolscribe did not stop the recording correctly, for example because it crashed. The audio and the events are valid up to the last write.

## `events.jsonl`

One JSON object per line. `t` is seconds from the start of the session.

```json
{"t": 14.32, "type": "note", "text": "Check quarterly targets"}
{"t": 52.1, "type": "bookmark", "label": "Decision on pricing"}
{"t": 96.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}
{"t": 310.55, "type": "pause", "action": "start"}
{"t": 330.9, "type": "pause", "action": "end"}
{"t": 340.0, "type": "mute", "action": "start"}
{"t": 352.5, "type": "mute", "action": "end"}
```

`channel` is `mic` or `system`. During a pause, smolscribe writes silence to the WAV files. The session clock continues, so `t` agrees with the wall clock. See [Record a session](recording.md#pause). During a mute, smolscribe writes silence to `mic.wav` only. See [Mute the microphone](recording.md#mute-the-microphone).

smolscribe writes each event as one line and flushes it to disk before it continues. If smolscribe stops during a write, the last line can be incomplete. When smolscribe reads the log, it ignores an incomplete last line and loads all the lines before it. A broken line in a different position is an error.

## `live.jsonl`

The app writes this file during a recording, when the speech model is on your computer. It has one JSON object for each final line of live text. `start` and `end` are seconds from the start of the session.

```json
{"channel": "mic", "start": 7.0, "end": 11.4, "text": "Yes. The export fix is merged."}
```

The file is a preview only. No step reads it, and the note never uses it. smolscribe writes and flushes each line like `events.jsonl`, and it reads an incomplete last line the same way. See [Live text](recording.md#live-text).

## `transcript.jsonl`

One utterance per line. The process stage writes this file, and each run replaces the full file.

```json
{"id": "u0001", "start": 14.2, "end": 17.8, "channel": "system", "speaker": null, "text": "So for Nimbus we need to…", "raw": "So for nim bus we need to…", "edited": false}
```

`start` and `end` are seconds from the start of the session, the same clock as `events.jsonl`. `raw` is the text before dictionary replacement, so you can see and undo each replacement. `speaker` is `null` until you label it in review. `edited` is `true` after you change the text by hand. When you delete a line in review, smolscribe removes it from the file.

A call line can also have a `voice` key, for example `"voice": "A"`. The process stage adds it when the [speaker voices model](doctor.md#speaker-voices) is on your computer. A line without a voice has no `voice` key.

If `transcript.jsonl` has labels or edits, a new process run first copies it to `transcript.prev.jsonl`. The new run has new utterances, so it cannot keep the labels and edits. The copy keeps them for you. Each copy replaces the copy before it.

## `voices.jsonl`

One time span of the call audio per line, and the voice that speaks in it. The process stage writes this file when the speaker voices model is on your computer. It does not change after that.

```json
{"start": 14.1, "end": 18.0, "voice": "A"}
```

`start` and `end` are seconds from the start of the session. smolscribe names the voices A, B, C, in the order that they first speak. A new process run reads this file and does not split the audio again. Delete the file to split the audio again.

## `annotations.jsonl`

The review screen writes this file when you add, move or delete a note. It holds all the notes and bookmarks of the session, in the same format as `events.jsonl`. Speaker marks, pauses and mutes stay in `events.jsonl` only.

```json
{"t": 27.9, "type": "note", "text": "Ask Sam for the review"}
{"t": 34.5, "type": "bookmark", "label": "Ship on Thursday"}
```

When this file exists, the note and the summary use its notes and bookmarks, and ignore the notes and bookmarks in `events.jsonl`. smolscribe never changes `events.jsonl` after the recording. To go back to the notes from the recording, delete `annotations.jsonl`.

smolscribe writes the full file on each change, so every line must be complete.
