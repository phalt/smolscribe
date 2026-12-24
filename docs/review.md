# Review a transcript

After smolscribe transcribes a session, the review screen opens. Use it to name the speakers, correct the text and move your notes before smolscribe writes the note.

![The review screen](screens/29-review.svg)

Press `w` to write the note. smolscribe saves each change immediately. You can press `Esc` to stop, and open the session again from the [sessions list](sessions.md).

| Key | What it does |
| --- | --- |
| `↑` `↓` | Move through the lines. |
| `Enter` | [Edit the line](#edit-the-text). |
| `l` | Name the speaker of this line. |
| `shift+L` | Name the speaker of this line and of the lines next to it. |
| `v` | Name the speaker of all the lines with this [voice](#voices). |
| `a` | Add a note after this line. |
| `m` | Move this note. |
| `d` | Delete this line, note or bookmark. |
| `u` | Undo the last label or delete. |
| `r` | [Transcribe again](#transcribe-again). |
| `w` | Write the note. |
| `Esc` | Close. |
| `shift+?` | Show all the keys. |

## Name the speakers

Press `l` and type a name. `Tab` completes a name that you used before.

`shift+L` labels a group of lines. The group has the lines before and after this line that have the same speaker. Lines from the other channel do not stop the group. The prompt shows the number of lines.

### Voices

If two or more people are on the call, smolscribe can split the call into voices. To use this, download **Speaker voices** on the [Models screen](doctor.md#speaker-voices).

Each call line then shows a voice, for example A, B or C. If smolscribe can suggest a name, the line shows it with a question mark, for example `A · Priya?`. The suggestion comes from your speaker marks, or from words such as "I'm Priya" in the transcript.

![Call lines with their voices](screens/97-review-voices.svg)

Press `v` to name a voice. The name goes on all the lines with that voice, except the lines that already have a different label. The prompt contains the suggestion. Press `Enter` to use it, or type a different name.

![The voice label prompt](screens/98-review-voice-label.svg)

A suggestion does not go into your note. Only a name that you give goes into the note.

**Check the result.** In tests with 5 real calls, about 80% of the lines had the correct voice, and about 70% of the suggestions were correct. To correct a line, press `l`. If one person has two voices, give both voices the same name.

For a better result, press `s` to mark the speakers while you record. smolscribe then knows the number of voices. If your marks name only one person, smolscribe does not split the call.

## Edit the text

Press `Enter` and change the line. Then press `Enter` again to save. The line shows "edited".

### Add words to the dictionary

After you correct a word, smolscribe shows a list of replacements for your [dictionary](notes.md#dictionary). Press `Enter` to add them, or `Esc` to close the list.

![The list of words to add to the dictionary](screens/92-review-add-words.svg)

| Key | What it does |
| --- | --- |
| `Space` | Select or clear a replacement. |
| `e` | Edit a replacement. Type it as `heard = correct`. |
| `Enter` | Add the selected replacements. |
| `Esc` | Close the list and add nothing. |

smolscribe also applies the new replacements to the other lines of this transcript, and to each new transcript. It does not change the lines that you edited.

![The message after smolscribe adds the words](screens/93-review-words-added.svg)

The list does not open if you only added or removed words, or if the change is small, for example `a` to `the`.

## Delete a line

Press `d` to delete a line, a note or a bookmark. smolscribe does not ask first. Press `u` to put it back. Press `u` again to put back the one before it.

`u` works until you close the review screen. After that, you must transcribe the session again to get a deleted line back. You cannot delete a pause.

## Move a note

Select a note or a bookmark and press `m`. Press `↑` or `↓` to move it. Then press `Enter` to save the new place, or `Esc` to keep the old place. The time of the note changes to the time of the line above it.

## Transcribe again

Press `r`, then press `y`, to transcribe the audio again. For example, do this after you change the speech model.

smolscribe keeps your notes and the voices. **It does not keep your labels and edits**, because the new transcript has different lines. It copies the old transcript to `transcript.prev.jsonl` in the session folder. If you press `Esc` during the transcription, nothing changes.
