# Sessions and audio

Press `l` on the start screen to see all your sessions, newest first. In this list, you can process a session, review it again, or delete its files.

![The sessions list](screens/37-sessions.svg)

| Key | What it does |
| --- | --- |
| `↑` `↓` | Move through the list. |
| `Enter` | Process a session that has no transcript, or review a session that has one. |
| `x` | [Delete the audio](#delete-audio). |
| `t` | [Delete the transcript](#delete-a-transcript). |
| `Esc` | Go back. |

The top bar shows the total size of your audio. The **Delete** column shows the date when smolscribe deletes the audio of each session.

## States

| State | What it means |
| --- | --- |
| Transcribed | The session has a transcript. |
| Not processed | The recording is complete, but the session has no transcript. |
| Unfinished | The recording did not stop correctly, for example after a crash. You can still process it. |
| Scrubbed | You or smolscribe deleted the transcript. |
| No audio | The session has no audio and no transcript. For example, the microphone did not start. |
| Unreadable | smolscribe cannot read the `meta.toml` file of the session. |

## Review a session again

Press `Enter` on a transcribed session to open the [review screen](review.md). When you press `w`, the wrap-up screen opens. Select the folder, then press `ctrl+s` to write the note.

smolscribe never replaces a note in your vault. It writes a second note, for example `2026-12-14 Release sync 2.md`.

## Delete audio

Press `x`, then press `y`. smolscribe keeps the transcript, the notes and the summary, so you can still review the session and write its note. Without audio, you cannot transcribe the session again.

![The delete question](screens/39-sessions-delete.svg)

### Audio retention

By default, smolscribe deletes the audio of a session after 7 days. It does this when the app starts, and tells you what it deleted.

- To keep the audio of a session, select **Keep** on the wrap-up screen.
- To change the number of days, go to Settings > General > **Delete audio after**. The new number applies to the sessions that you wrap up after the change.

smolscribe never deletes audio that it did not transcribe, because the audio is then the only copy.

## Delete a transcript

Press `t`, then press `y`. smolscribe deletes the transcript, your notes, the summary, and the copy of the note in the session folder. The note in your vault does not change.

![The delete transcript question](screens/94-sessions-delete-transcript.svg)

The session stays in the list as **Scrubbed**, with its date, title and length. You cannot review it or write its note again. smolscribe keeps the audio until the date in the **Delete** column.

### Transcript retention

By default, smolscribe keeps all transcripts. To delete them automatically, set a number of days in Settings > General > **Delete text after**. smolscribe counts the days from the time when it wrote the note to your vault. `0` keeps all transcripts.

smolscribe never deletes the transcript of a session that has no note in your vault. It has no record of the notes that version 0.1.0 wrote, so use `t` for those sessions.
