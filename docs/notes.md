# Notes

## Wrap up in the app

When you stop a recording, the wrap-up screen opens.

![The wrap-up screen with an empty title](screens/106-wizard-auto-title.svg)

| Row | What it sets |
| --- | --- |
| Profile | The [type of session](config.md#profiles), for example a meeting or a voice note. |
| Title | The title of the note. If you leave it empty and the summary is on, Ollama [suggests a title](summary.md#title-and-tags). |
| Note | The note that gets this session. This row shows only for a profile that [keeps many sessions in one note](config.md#one-note-for-many-sessions). |
| Folder | The folder in your vault. To make a new folder, type its name. |
| Audio | Delete the audio after a number of days, or keep it. |
| Summary | On or off. This row shows only when you have set a [summary model](summary.md). |
| Voices | On or off: [split the call into voices](review.md#voices). This row shows only if you have the voices model. The default is Off if your speaker marks name only one person. |

Press `↑` and `↓` to move, and `Enter` to change a row. Press `ctrl+s` to start the transcription.

In a list, type some letters to filter it. The letters do not have to be next to each other. For example, `mip` finds `Meetings/Inbox/Planning`.

To do this later, press `Esc`. smolscribe keeps your choices, except **Voices**, and the session stays in the [sessions list](sessions.md).

![The processing screen](screens/23-processing.svg)

After the transcription, the [review screen](review.md) opens. Press `w` there to write the note to your vault. If smolscribe cannot write to the vault, it shows the error and saves the note as `note.md` in the session folder.

## Dictionary

A speech model can hear a name incorrectly. For example, it can write "nim bus" when a person says "Nimbus". The dictionary corrects these errors. Edit it in Settings > **Dictionary**, or in the config:

```toml
[dictionary]
terms = ["Nimbus"]
replace = { "nim bus" = "Nimbus" }
```

**Replacements** (`replace`) change an incorrect phrase to the correct phrase in each transcript. smolscribe replaces whole words only. Upper case and lower case are the same. If two phrases match in the same place, smolscribe uses the longer phrase.

**Terms** (`terms`) are names that the summary must spell correctly. smolscribe sends them to Ollama. They do not change the transcript.

!!! warning "One-word replacements"
    A one-word replacement changes that word in every place. If you replace "bus" with "Nimbus", then "take the bus" becomes "take the Nimbus". Use two or more words if you can. smolscribe shows a warning for each one-word replacement.

You can also [add replacements during the review](review.md#add-words-to-the-dictionary).

smolscribe always keeps the original text. To apply new replacements to an old session, process it again.

## Speakers

smolscribe uses the first name that it finds in this list:

1. The label that you gave the line in review.
2. For a line from the call, the last speaker mark (`s`) before the line.
3. Your name for the microphone, and "Them" for the call.

## The note

This is the default layout:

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

We agreed to ship Nimbus before Friday.

## Key points

- [[#^t-00-15|00:15]] Bookmark: Nimbus deadline

## Transcript

**Sam** `00:14`: So for Nimbus we need to ship.

> [!important] Bookmark at 00:15
> Nimbus deadline
> ^t-00-15

**Paul** `00:21`: Agreed.
```

The note shows your notes and bookmarks at their times in the transcript. **Key points** has a link to each one. A pause shows as one line, for example "Paused from 05:10 to 05:30".

If a session has no summary, or has no notes and bookmarks, the note does not have those sections.

## Templates

A template sets the layout of the note. To write your own template, or to keep your templates in your vault, see [Templates](templates.md).

## Writing to the vault

The file name is the date and the title, for example `2026-12-13 Sprint planning.md`. smolscribe removes the characters that Obsidian does not allow in a file name.

smolscribe never replaces a file. If the file exists, smolscribe writes `2026-12-13 Sprint planning 2.md`. It never writes outside your vault.

### Folders from the date and the title

A folder can have placeholders. smolscribe fills them when it writes the note:

```toml
[profiles.meeting]
folder = "Meetings/{{ date }}/{{ slug }}"
```

For a meeting on 15 December 2026 with the title "Decomposition meeting", the note goes in `Meetings/2026-12-15/decomposition-meeting/`. smolscribe makes each folder that does not exist.

| Placeholder | Example |
| --- | --- |
| `{{ date }}` | `2026-12-15` |
| `{{ year }}` | `2026` |
| `{{ month }}` | `12` |
| `{{ day }}` | `15` |
| `{{ title }}` | `Decomposition meeting` |
| `{{ slug }}` | `decomposition-meeting` |
| `{{ profile }}` | `meeting` |

The date is the day when the session started. If there is no title, `{{ title }}` is the session id. A `/` in a title does not make a folder.

![The folder list with a folder that has placeholders](screens/78-wizard-folder-placeholders.svg)
