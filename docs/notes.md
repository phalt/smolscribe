# Notes

After the process stage, smolscribe makes a Markdown note from the session files. This page tells you how smolscribe fixes names in the transcript, puts your notes in the transcript, and writes the note to your vault.

## Dictionary

The speech model can hear a name incorrectly. For example, it can write "crack end" when someone says "Kraken". The dictionary corrects these errors.

```toml
[dictionary]
terms = ["Kraken"]
replace = { "crack end" = "Kraken" }
```

`terms` is a list of words for the speech model. The model can use the list to spell those words correctly. The list does not make sure that the model spells them correctly.

`replace` maps an incorrect phrase to the correct phrase. smolscribe applies `replace` to the text of each utterance after the speech model. The result does not depend on the speech model.

These are the replacement rules:

- smolscribe replaces whole words only. "crack end" does not change "crack ending".
- Upper case and lower case are the same.
- A space in a phrase matches one or more spaces or line breaks in the transcript.
- If two phrases start at the same word, the longer phrase wins.
- smolscribe does not replace a word that a replacement put in the transcript.

smolscribe keeps the text from the speech model in the `raw` field of `transcript.jsonl`. Each run makes the text again from `raw`, so a change to `replace` applies to old sessions when you process them again. If you edited an utterance by hand, smolscribe keeps your edit.

!!! warning "One-word phrases"
    A one-word phrase changes that word in every place. If you map "crack" to "Kraken", then "crack the code" becomes "Kraken the code". smolscribe shows a warning for each one-word phrase. Use two or more words if you can.

## Where your notes go

You add notes, bookmarks and pauses while you record. Each one has a time. smolscribe puts each one after the last utterance that started at or before that time. If the time is in the middle of an utterance, the note goes after that utterance.

If a note is earlier than the first utterance, smolscribe puts it in the "Before the transcript starts" section.

A pause shows in the transcript as one line, for example "Paused from 05:10 to 05:30". If the recording stopped during a pause, the line says "Paused from 05:10 to the end".

smolscribe does not write the notes into `transcript.jsonl`. It puts them in the transcript each time it makes the note. If you add or move a note in review, smolscribe reads the notes and bookmarks from `annotations.jsonl` instead of `events.jsonl`. See [Review a transcript](review.md).

## Speakers

smolscribe finds the speaker of each utterance in this order:

1. The name that you gave the utterance in review.
2. The last speaker mark on the same channel, at or before the start of the utterance.
3. Your name for the `mic` channel, and "Them" for the `system` channel.

## The note

The default template makes a note like this one:

```markdown
---
title: "Sprint planning"
date: 2026-12-13
time: "14:00"
type: "planning"
duration: "01:00:12"
participants: ["Paul", "Sam"]
consent: "confirmed 2026-12-13T13:59"
source: smolscribe
---

## Summary

We agreed to ship Kraken before Friday.

## Key points

- [[#^t-00-15|00:15]] Bookmark: Kraken deadline

## Transcript

**Sam** `00:14`: So for Kraken we need to ship.

> [!important] Bookmark at 00:15
> Kraken deadline
> ^t-00-15

**Paul** `00:21`: Agreed.
```

Each note and bookmark gets an Obsidian block ID, for example `^t-00-15`. The ID is the last line of the callout, so Obsidian does not show it in reading view. The ID comes from the time. If two notes have the same second, the second note gets `-2` at the end of its ID. Each line in "Key points" is a link to its block. Click the time to go to the note in the transcript.

The note has no "Summary" section if there is no summary. It has no "Key points" section if you did not add notes or bookmarks.

## Templates

Templates are [Jinja](https://jinja.palletsprojects.com/) files. smolscribe includes `default.md.j2`. Each profile in the config names its template. To change the note, put a template with the same name in your templates folder. To keep your templates in your Obsidian vault, see [Where templates live](templates.md#where-templates-live). smolscribe uses your template, not the included template. To add a template, see [Profiles](config.md#profiles). For each value that a template gets, see the [Templates](templates.md) reference.

A template can add each session to one note. In that case, the template gets `running_note`. `running_note.name` is the note name. `running_note.appending` is `false` when the session creates the note, and `true` when the note exists. For a new note per session, `running_note` is empty. See [One note for many sessions](config.md#one-note-for-many-sessions).

## Writing to the vault

smolscribe writes the note to a folder in your vault, for example `Meetings/Inbox`. The file name is the date and the title, for example `2026-12-13 Sprint planning.md`. smolscribe removes characters that Obsidian does not allow in a file name: `\ / : * ? " < > | # ^ [ ]`.

smolscribe never replaces a file in your vault. If `2026-12-13 Sprint planning.md` exists, smolscribe writes `2026-12-13 Sprint planning 2.md`. You can edit a note in Obsidian, and a new write does not change your edits.

smolscribe does not write outside the vault. A folder that goes outside the vault, for example `../Other`, is an error.

### Folders from the date and the title

A folder can have placeholders. smolscribe fills them when it writes the note, and makes each folder that does not exist. Use the same `{{ }}` form as a template:

```toml
[profiles.meeting]
folder = "Meetings/{{ date }}/{{ slug }}"
```

For a meeting on 15 December 2026 with the title "Decomposition meeting", the note goes in `Meetings/2026-12-15/decomposition-meeting/`.

| Placeholder | Value | Example |
| --- | --- | --- |
| `{{ date }}` | The date that the session started | `2026-12-15` |
| `{{ year }}` | The year | `2026` |
| `{{ month }}` | The month, with two digits | `12` |
| `{{ day }}` | The day, with two digits | `15` |
| `{{ title }}` | The title, or the session id if there is no title | `Decomposition meeting` |
| `{{ slug }}` | The title in lower case, with `-` between words | `decomposition-meeting` |
| `{{ profile }}` | The profile name | `meeting` |

smolscribe removes the characters that Obsidian does not allow from each value. A `/` in a title does not make a folder. An unknown placeholder, for example `{{ week }}`, is an error when smolscribe loads or saves the config.

The wrap-up screen shows the folder with its placeholders. The folder list shows it first, so `Enter` keeps it:

![The folder list with a folder that has placeholders](screens/78-wizard-folder-placeholders.svg)

## Wrap up in the app

When you stop a recording in the app, the wrap-up screen opens. It has one row for each choice:

| Row | What it sets |
| --- | --- |
| Profile | The profile for the note. A meeting starts with the `meeting` profile. A voice note starts with the `voice_note` profile. |
| Title | The note title. The file name is the date and the title. If you type no title and the summary is on, the row shows `Auto`, and you get the title from Ollama to edit after the summary. See [Title and tags](summary.md#title-and-tags). Without a summary, smolscribe uses the session id. |
| Note | Only for a profile with `write = "append"`. The note that gets this session. Pick a note in the folder, or type a new name. |
| Folder | The vault folder. Pick a folder, or type a new folder. smolscribe makes a new folder when it writes the note. The folder can have [placeholders](#folders-from-the-date-and-the-title). |
| Audio | "Delete in N days" or "Keep". N is `general.audio_retention_days`. The row shows only when `general.ask_keep_audio` is `true`. |
| Summary | On or off. The row shows only when `llm.enabled` is `true` and `llm.model` has a model name. The profile sets the first value. |
| Voices | On or off: split the call into voices for this session. See [Voices](review.md#voices). The row shows only for a meeting when `asr.voices` is `true` and the speaker voices model is on your computer. It starts at off when your speaker marks name only one person, because then the call has only one voice. smolscribe does not keep this choice in `meta.toml`. |

![The wrap-up screen with an empty title](screens/101-wizard-auto-title.svg)

These are the keys:

| Key | Action |
| --- | --- |
| `↑` `↓` | Moves to the next row or the previous row. |
| `Enter` | Opens the list for Profile, Note or Folder, or changes Audio, Summary or Voices. |
| `ctrl+s` | Transcribes the session and opens the review screen. |
| `Esc` | Closes the wrap-up screen. The session stays in the sessions folder. You can process it later with `smolscribe process`. |

In a list, type some letters to filter it. The letters must be in the same order as in the name, but they do not have to be next to each other. For example, `mip` finds `Meetings/Inbox/Planning`. Press `Enter` to pick the line that is highlighted.

smolscribe writes each choice to `meta.toml` immediately. If you quit the app, you keep your choices.

Then the processing screen shows a bar for each channel. A spinner turns beside the step that runs, so you can see that the summary is not stuck. A line under the bars tells you what the step does, for example "Telling the voices apart". The line changes every 4 seconds. `Esc` stops processing at the next 2-minute part of the audio and goes back to the wrap-up screen. `transcript.jsonl` does not change when you stop processing.

![The processing screen](screens/23-processing.svg)

Then the review screen opens. There you label the speakers, correct the text and move your notes. Press `w` to write the note. See [Review a transcript](review.md).

If the summary is on, smolscribe sends the transcript to Ollama after the transcription. If the summary fails, smolscribe writes the note without it, and the app shows the reason.

When the note is in the vault, the app shows its path. If smolscribe cannot write to the vault, the app shows the error and keeps the note as `note.md` in the session folder.

If the speech model is not on your computer, the Models screen opens before processing. Download a model there, then press `Esc` to continue. See [Doctor and models](doctor.md).
