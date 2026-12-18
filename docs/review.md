# Review a transcript

After the app transcribes a session, the review screen opens. It shows each line of the transcript with its time and its speaker, and your notes, bookmarks and pauses between the lines. Use it to label the speakers, correct the text, delete lines and move your notes. Then press `w` to write the note.

![The review screen](screens/29-review.svg)

Each change goes to the session folder immediately. If you quit the app, you keep your changes.

## Keys

| Key | Action |
| --- | --- |
| `↑` `↓` | Moves to the next line or the previous line. |
| `Enter` | Edits the text of the line. See [Edit the text](#edit-the-text). |
| `l` | Labels the speaker of the line. |
| `shift+L` | Labels the speaker of the line and of the lines next to it. See [Label many lines](#label-many-lines). |
| `v` | Labels the lines of the voice of the line. See [Voices](#voices). |
| `a` | Adds a note after the line. |
| `m` | Moves the note under the cursor. See [Move a note](#move-a-note). |
| `d` | Deletes the line, note or bookmark under the cursor. See [Delete a line](#delete-a-line). |
| `u` | Undoes the last label, or puts back the last line, note or bookmark that you deleted. |
| `r` | Transcribes the session again, after a question. See [Transcribe again](#transcribe-again). |
| `w` | Makes the summary if it is on, then writes the note into the vault. |
| `Esc` | Closes the review screen. The session stays in the sessions folder. |
| `shift+?` | Shows the keys. |

The bar at the bottom of the screen shows `u` only after you label or delete. It shows `v` only on a line that has a voice.

## Speakers

A line from the call shows "Them" in grey when it has no label and no speaker mark. A name in blue comes from a label or from a speaker mark. Your lines show your name.

When you type a name, press Tab to complete it. The names come from the labels and speaker marks of this session first, then of your other sessions.

A label goes into the `speaker` field of the line in `transcript.jsonl`. A label always wins over a speaker mark. See [Speakers](notes.md#speakers).

### Label many lines

`shift+L` labels a group of lines on the same channel. The group starts at the line under the cursor. It includes each line before and after it on the same channel that has the same speaker. Lines from the other channel do not stop the group. For example, if three call lines in a row show "Sam", `shift+L` on one of them labels all three, also when your lines are between them.

The prompt shows the number of lines, for example "Speaker for 3 lines".

### Voices

If the [speaker voices model](doctor.md#speaker-voices) is on your computer and Settings > Transcription > Voices is on, processing splits the call audio into voices: A, B, C. Your microphone is always you. Each call line gets the voice that speaks most of it.

![Call lines with their voices](screens/97-review-voices.svg)

Each speaker name and each voice has its own colour from the theme, in the order that they first speak. A label is bold. A voice without a label is not bold. Your own lines use the main colour of the theme, and "Them" is grey.

A call line without a label shows its voice. If smolscribe can suggest a name, the line also shows the name and a question mark, for example `A · Priya?`. The suggestion comes from:

- A speaker mark. The voice of the first call line in the 15 seconds after the mark gets the name of the mark. "All", "Everyone", "Them", "Others" and "Room" are not names.
- An introduction in the text, for example "I'm Henry".

If the marks and the text give a voice more than one name, the name that occurs most is the suggestion.

`v` labels the lines of the voice under the cursor. It changes only the lines with the same label as the line under the cursor, so a line that you labelled with `l` keeps its label. On a line without a label, `v` labels all the lines of the voice that have no label. The prompt shows the voice and the number of lines, and the suggestion is already in it. Press `Enter` to use the suggestion, or type a different name.

![The voice label prompt](screens/98-review-voice-label.svg)

![The voice is labelled](screens/99-review-voice-labelled.svg)

A suggestion is not a label. The note and the summary do not use it. Only a name that you give with `l`, `shift+L` or `v` goes into the note. A line without a label uses the speaker mark before it, or "Them".

The voice split is not always correct. In tests with 5 real calls, about 80% of the lines were in the correct voice, and about 70% of the suggestions were correct. So check the lines after you label a voice, and use `l` to correct a line. `u` undoes the last label.

To skip the split for one session, set Voices to off on the wrap-up screen. See [Wrap up in the app](notes.md#wrap-up-in-the-app). When your speaker marks name only one person, smolscribe does not split the call, because it has only one voice. `smolscribe process` also skips it then.

When you have speaker marks, smolscribe uses the number of different names in the marks as the number of voices. Then the number of voices is usually correct. Without marks, smolscribe finds the number of voices itself, and can find more voices than people. Then two voices can be the same person. Label both with the same name.

## Edit the text

`Enter` opens the text of the line. Change it and press `Enter` to save. `Esc` keeps the old text.

smolscribe writes the new text to the `text` field and sets `edited` to `true`. The `raw` field keeps the text from the speech model. An edited line shows "edited" after its text.

### Add words to the dictionary

After you save an edit, smolscribe compares the old text and the new text word by word. Each changed group of up to four words can become a replacement in the dictionary. smolscribe shows these replacements in a list, for example `flu mocks = Flumox`.

![The list of words to add to the dictionary](screens/92-review-add-words.svg)

| Key | Action |
| --- | --- |
| `Space` | Selects or clears the replacement under the cursor. All replacements start selected. |
| `e` | Edits the replacement under the cursor. Type it as `heard = correct`. |
| `Enter` | Adds the selected replacements to the dictionary. |
| `Esc` | Closes the list. The dictionary does not change. |

smolscribe does not show a replacement in these cases:

- The edit adds words or removes words, but does not change words.
- The new words are short and in lower case, for example `a` to `the`.
- The edit only adds a capital letter to the first word.
- The dictionary already has a replacement for the old words.

A replacement with one old word gets the mark **⚠ one word**, as on the [Dictionary screen](settings.md#dictionary).

smolscribe saves the replacements to `config.toml`. Then it applies them to the other lines of this session that you did not edit. The message at the bottom shows the number of lines that changed. The next transcript of each session also uses the replacements.

![The message after smolscribe adds the words](screens/93-review-words-added.svg)

## Delete a line

`d` deletes the line under the cursor immediately. You can delete a transcript line, a note or a bookmark. You cannot delete a pause.

`u` puts back the last line that you deleted, in its old place. Press `u` again to put back the line that you deleted before that. `u` works until you close the review screen.

smolscribe removes a deleted transcript line from `transcript.jsonl`. The note and the summary do not use it. A note after a deleted line stays at its time, so it goes after the line before.

smolscribe removes a deleted note or bookmark from `annotations.jsonl`. The recording log `events.jsonl` does not change.

After you close the review screen, you can get the deleted transcript lines back only if you transcribe the session again with `r`. This also removes your labels and edits.

## Notes

`a` adds a note after the line under the cursor. The note gets the start time of that line.

### Move a note

Put the cursor on a note or a bookmark, then press `m`. Press `↑` or `↓` to move it. The time of the note changes to the start time of the line before it. Press `Enter` to save the new place, or `Esc` to keep the old place.

The recording log `events.jsonl` never changes. When you add, move or delete a note, smolscribe writes all the notes and bookmarks to `annotations.jsonl`. The note and the summary use that file. See [Session files](session-files.md#annotationsjsonl).

## Transcribe again

`r` asks a question first. If you answer `y`, smolscribe transcribes the audio again and opens the review screen with the new transcript.

A new transcript has new lines, so smolscribe cannot keep the labels and edits. Before the new run, smolscribe copies the reviewed transcript to `transcript.prev.jsonl`. Your notes stay in their places, because each note has a time. The voices stay too: smolscribe gives the new lines their voices from `voices.jsonl`, and does not split the audio again.

If you stop the new run with `Esc`, `transcript.jsonl` does not change.
