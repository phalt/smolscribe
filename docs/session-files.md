# Session files

smolscribe keeps each session in a folder of plain text and audio files. You can read them, copy them or use them in your own scripts. smolscribe reads the same files when you open an old session.

The session folders are in `~/.local/share/smolscribe/sessions/`. The name of a folder is the time when the session started. The name never changes.

```
2026-12-13_140005/
├── meta.toml              # title, times, consent, devices, model
├── mic.wav                # your microphone
├── system.wav             # the call (meetings only)
├── events.jsonl           # notes, bookmarks, speaker marks, pauses and mutes
├── live.jsonl             # the live text preview
├── transcript.jsonl       # one line for each utterance
├── transcript.prev.jsonl  # the reviewed transcript before the last new transcription
├── voices.jsonl           # the voices on the call, if the voice split is on
├── annotations.jsonl      # notes and bookmarks, if you changed them in review
├── summary.md             # optional
├── labels.toml            # the suggested title and tags, if there are any
└── note.md                # the copy of the note in the session folder
```

The folder has a `note.md` if you used `smolscribe process` or `smolscribe summarise`, or if the app could not write to your vault.

The sessions folder also has two other files. `notes-index.jsonl` is the index for [Ask your notes](ask.md), and you can delete it at any time. `smol-finds.jsonl` lists the [items](settings.md#items) that Smol found. If you delete it, the list of items is empty again.

In a `.jsonl` file, each line is one JSON object. Times are in seconds from the start of the session. If you edit a file by hand, use only the fields on this page. If smolscribe finds an unknown field, it stops and shows the file and the line.

## Disk space

The audio uses almost all the space. One hour from one source is about 330 MiB at 48 kHz. At 24 kHz, the rate of AirPods, it is about 165 MiB. The text of a one-hour session is less than 1 MiB.

## `meta.toml`

smolscribe writes this file before the recording starts, and adds more tables later. If a value is not known yet, the file does not have the key. Each time has your UTC offset.

```toml
[session]
id = "2026-12-13_140005"
title = "Sprint planning"
slug = "sprint-planning"
profile = "planning"
created = 2026-12-13T14:00:05+00:00
ended_at = 2026-12-13T15:00:17+00:00  # missing if the recording did not stop correctly
duration_s = 3612.4

[consent]                             # meetings only
confirmed_at = 2026-12-13T13:59:25+00:00
participants_consent = true
self_confirmed = true

[capture]
mic_device = "MacBook Pro Microphone"
system_source = "coreaudio-tap"       # "pulse-monitor" on Linux
mic_offset_s = 0.0                    # seconds from the session start to the first audio
system_offset_s = 0.042
system_missing = false                # true if the call audio did not start

[asr]
backend = "parakeet-mlx"
model = "mlx-community/parakeet-tdt-0.6b-v3"
processed_at = 2026-12-13T15:10:00+00:00

[retention]
keep_audio = false
delete_after = 2026-12-20
note_written_at = 2026-12-13T15:12:40+00:00
audio_deleted_at = 2026-12-20T09:02:11+00:00
transcript_deleted_at = 2027-01-12T09:02:11+00:00
```

[Sessions and audio](sessions.md#audio-retention) tells you when smolscribe deletes files.

## `events.jsonl`

This file has all your actions during the recording. smolscribe writes each action immediately, and does not change the file after the recording.

```json
{"t": 14.32, "type": "note", "text": "Check quarterly targets"}
{"t": 52.1, "type": "bookmark", "label": "Decision on pricing"}
{"t": 96.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}
{"t": 310.55, "type": "pause", "action": "start"}
{"t": 330.9, "type": "pause", "action": "end"}
{"t": 340.0, "type": "mute", "action": "start"}
{"t": 352.5, "type": "mute", "action": "end"}
```

`channel` is `mic` for your microphone or `system` for the call. A pause or a mute is silence in the WAV files, so the times always agree with the audio.

After a crash, the last line can be incomplete. smolscribe ignores that line and reads the other lines.

## `live.jsonl`

This file has the [live text](recording.md#live-text) from the recording. smolscribe does not use it later, but you can read it after a crash.

```json
{"channel": "mic", "start": 7.0, "end": 11.4, "text": "Yes. The export fix is merged."}
```

## `transcript.jsonl`

```json
{"id": "u0001", "start": 14.2, "end": 17.8, "channel": "system", "speaker": null, "text": "So for Nimbus we need to…", "raw": "So for nim bus we need to…", "edited": false, "voice": "A"}
```

| Field | What it holds |
| --- | --- |
| `text` | The text that goes into your note. |
| `raw` | The text from the speech model, before the dictionary and your edits. |
| `speaker` | The name that you gave the line in review, or `null`. |
| `edited` | `true` if you edited the text. |
| `voice` | The [voice](review.md#voices). A line without a voice does not have this field. |

## `voices.jsonl`

```json
{"start": 14.1, "end": 18.0, "voice": "A"}
```

The names of the voices are A, B, C, in the order that they first speak. smolscribe uses this file again when you process the session again. To split the call again, delete the file.

## `annotations.jsonl`

When you add, move or delete a note in review, smolscribe writes all the notes and bookmarks to this file. The format is the same as in `events.jsonl`. smolscribe then uses this file in place of the notes and bookmarks in `events.jsonl`. To go back to your original notes, delete this file.
