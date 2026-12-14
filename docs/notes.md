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

smolscribe does not write the notes into `transcript.jsonl`. It puts them in the transcript each time it makes the note.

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

Templates are [Jinja](https://jinja.palletsprojects.com/) files. smolscribe includes `default.md.j2`. Each profile in the config names its template. To change the note, put a template with the same name in `~/.config/smolscribe/templates/`. smolscribe uses your template, not the included template. To add a template, see [Profiles](config.md#profiles).

A template can add each session to one note. In that case, the template gets `running_note`. `running_note.name` is the note name. `running_note.appending` is `false` when the session creates the note, and `true` when the note exists. For a new note per session, `running_note` is empty. See [One note for many sessions](config.md#one-note-for-many-sessions).

## Writing to the vault

smolscribe writes the note to a folder in your vault, for example `Meetings/Inbox`. The file name is the date and the title, for example `2026-12-13 Sprint planning.md`. smolscribe removes characters that Obsidian does not allow in a file name: `\ / : * ? " < > | # ^ [ ]`.

smolscribe never replaces a file in your vault. If `2026-12-13 Sprint planning.md` exists, smolscribe writes `2026-12-13 Sprint planning 2.md`. You can edit a note in Obsidian, and a new write does not change your edits.

smolscribe does not write outside the vault. A folder that goes outside the vault, for example `../Other`, is an error.
