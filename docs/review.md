# Review a transcript

After the app transcribes a session, the review screen opens. It shows each line of the transcript with its time and its speaker, and your notes, bookmarks and pauses between the lines. Use it to label the speakers, correct the text and move your notes. Then press `w` to write the note.

![The review screen](screens/29-review.svg)

Each change goes to the session folder immediately. If you quit the app, you keep your changes.

## Keys

| Key | Action |
| --- | --- |
| `↑` `↓` | Moves to the next line or the previous line. |
| `Enter` | Edits the text of the line. |
| `l` | Labels the speaker of the line. |
| `L` | Labels the speaker of the line and of the lines next to it. See [Label many lines](#label-many-lines). |
| `a` | Adds a note after the line. |
| `m` | Moves the note under the cursor. See [Move a note](#move-a-note). |
| `r` | Transcribes the session again, after a question. See [Transcribe again](#transcribe-again). |
| `w` | Makes the summary if it is on, then writes the note into the vault. |
| `Esc` | Closes the review screen. The session stays in the sessions folder. |
| `?` | Shows the keys. |

## Speakers

A line from the call shows "Them" in grey when it has no label and no speaker mark. A name in blue comes from a label or from a speaker mark. Your lines show your name.

When you type a name, press Tab to complete it. The names come from the labels and speaker marks of this session first, then of your other sessions.

A label goes into the `speaker` field of the line in `transcript.jsonl`. A label always wins over a speaker mark. See [Speakers](notes.md#speakers).

### Label many lines

`L` labels a group of lines on the same channel. The group starts at the line under the cursor. It includes each line before and after it on the same channel that has the same speaker. Lines from the other channel do not stop the group. For example, if three call lines in a row show "Sam", `L` on one of them labels all three, also when your lines are between them.

The prompt shows the number of lines, for example "Speaker for 3 lines".

## Edit the text

`Enter` opens the text of the line. Change it and press `Enter` to save. `Esc` keeps the old text.

smolscribe writes the new text to the `text` field and sets `edited` to `true`. The `raw` field keeps the text from the speech model. An edited line shows "edited" after its text.

## Notes

`a` adds a note after the line under the cursor. The note gets the start time of that line.

### Move a note

Put the cursor on a note or a bookmark, then press `m`. Press `↑` or `↓` to move it. The time of the note changes to the start time of the line before it. Press `Enter` to save the new place, or `Esc` to keep the old place.

The recording log `events.jsonl` never changes. When you add or move a note, smolscribe writes all the notes and bookmarks to `annotations.jsonl`. The note and the summary use that file. See [Session files](session-files.md#annotationsjsonl).

## Transcribe again

`r` asks a question first. If you answer `y`, smolscribe transcribes the audio again and opens the review screen with the new transcript.

A new transcript has new lines, so smolscribe cannot keep the labels and edits. Before the new run, smolscribe copies the reviewed transcript to `transcript.prev.jsonl`. Your notes stay in their places, because each note has a time.

If you stop the new run with `Esc`, `transcript.jsonl` does not change.
