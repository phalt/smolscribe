# Sessions and audio

The sessions list shows each session in the sessions folder, newest first. Use it to process a session later, to review a session again, and to delete audio and transcripts that you do not need.

Press `l` on the start screen to open the list.

![The sessions list](screens/37-sessions.svg)

## Columns

| Column | Value |
| --- | --- |
| Started | The date and time when the recording started. |
| Title | The title from the wrap-up screen. A session with no title shows "Meeting" or "Voice note" in grey. |
| Length | The length of the recording. |
| State | See [States](#states). |
| Audio | The size of `mic.wav` and `system.wav`. "Deleted" means that smolscribe deleted the audio. |
| Delete | The date when smolscribe deletes the audio, or "Keep". |

A size below 1 MB shows in KB.

The top bar shows the total size of the audio of all the sessions.

## States

| State | Meaning |
| --- | --- |
| Transcribed | The session has a `transcript.jsonl`. |
| Scrubbed | You or smolscribe deleted the transcript files. See [Delete a transcript](#delete-a-transcript). |
| Not processed | The recording stopped correctly, but the session has no transcript. For example, you pressed `Esc` on the wrap-up screen. |
| Unfinished | The recording did not stop correctly, for example because the app crashed. The audio is valid up to the last second before the crash. |
| No audio | The session has no audio and no transcript. For example, the microphone did not start. |
| Unreadable | smolscribe cannot read `meta.toml`. |

When one or more sessions are not processed or unfinished, the start screen shows the number below the model name.

## Keys

| Key | Action |
| --- | --- |
| `↑` `↓` | Moves to the next session or the previous session. |
| `Enter` | On a session that is not processed or unfinished: opens the wrap-up screen, then transcribes the session. On a transcribed session: opens the review screen. |
| `x` | Deletes the audio of a transcribed or scrubbed session, after a question. |
| `t` | Deletes the transcript files of a transcribed session, after a question. |
| `Esc` | Goes back to the start screen. |

The footer shows only the keys that you can use on the session under the cursor.

## Review a session again

`Enter` on a transcribed session opens the [review screen](review.md). When you press `w`, the wrap-up screen opens. Pick the folder, and for an append profile the note, then press `ctrl+s` to write the note. smolscribe never replaces a note in the vault, so a second write makes a new note. For example, the second note is `2026-12-14 Release sync 2.md`.

## Delete audio

`x` asks before it deletes. Press `y` to delete the audio, or `n` to keep it.

![The delete question](screens/39-sessions-delete.svg)

smolscribe deletes only `mic.wav` and `system.wav` in the session folder. It keeps the transcript, the notes, the summary and `meta.toml`. Then it writes the time to `audio_deleted_at` in `meta.toml`.

Without audio, you cannot transcribe the session again. You can still review it and write the note.

## Audio retention

When the app starts, it deletes the audio of each session that agrees with all these conditions:

- The session has a `transcript.jsonl`.
- `keep_audio` in `meta.toml` is `false`.
- The `delete_after` date in `meta.toml` is today or before today.

A message shows the number of sessions and the size that smolscribe deleted.

The wrap-up screen sets these values. "Delete in N days" sets `delete_after` to today plus `general.audio_retention_days`. "Keep" sets `keep_audio = true` and no date. See [Configuration](config.md).

smolscribe never deletes the audio of a session that has no transcript, because the audio is the only copy of that session. A scrubbed session is the exception: you deleted the transcript, so the audio can go too. Audio retention never deletes a text file. If `meta.toml` is unreadable, smolscribe keeps the audio of that session.

## Delete a transcript

`t` asks before it deletes. Press `y` to delete the transcript files, or `n` to keep them.

![The delete transcript question](screens/94-sessions-delete-transcript.svg)

smolscribe deletes these files in the session folder:

- `transcript.jsonl` and `transcript.prev.jsonl`
- `voices.jsonl`
- `live.jsonl`
- `events.jsonl` and `annotations.jsonl`
- `summary.md`
- `note.md`

It keeps `meta.toml`, so the session stays in the list with its date, title and length. It keeps the audio, which has its own [retention](#audio-retention). It never changes the note in your vault. Then it writes the time to `transcript_deleted_at` in `meta.toml`.

![After the delete](screens/95-sessions-transcript-deleted.svg)

The state of the session changes to "Scrubbed". You cannot review the session or write the note again. The start screen does not count its words.

## Transcript retention

Set `general.transcript_retention_days` to more than `0` to delete transcripts automatically. In Settings, this is General > Delete text after. The default is `0`, and smolscribe then keeps all transcripts.

When smolscribe writes a note into the vault, it writes the time to `note_written_at` in `meta.toml`. When the app starts, it deletes the transcript files of each session that agrees with all these conditions:

- The session has a `transcript.jsonl`.
- `note_written_at` in `meta.toml` is `transcript_retention_days` days or more before today.

A message shows the number of sessions and the size that smolscribe deleted.

smolscribe never deletes the transcript of a session that has no note in the vault, because the transcript is then the only copy of the text. A session that you processed before this setting existed has no `note_written_at`. Use `t` to delete its transcript.
