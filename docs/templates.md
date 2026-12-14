# Templates

A template sets the text of the note that smolscribe writes into your vault. This page lists each value that a template gets, the filters, the rules of the template engine and a full example. A person or a language model can use this page alone to write a correct template.

## Summary

- A template is a [Jinja](https://jinja.palletsprojects.com/en/stable/templates/) file. The output is Markdown.
- Each profile in the config names its template with `template`. See [Profiles](config.md#profiles).
- smolscribe includes one template: `default.md.j2`.
- Your templates go in your templates folder, `general.templates_dir`. The default is `~/.config/smolscribe/templates/`.
- A template gets the values in [Values](#values). A value that does not exist is an error.
- A template has no `{% extends %}` parent and no required blocks. smolscribe writes all the output of the template, and nothing else.

## Where templates live

When smolscribe renders a note, it looks for the template file of the profile in this order:

1. Your templates folder, `general.templates_dir`. The default is `~/.config/smolscribe/templates/`. A relative path starts in `~/.config/smolscribe/`.
2. The templates that smolscribe includes.

A file in your folder with the same name as an included template replaces the included template. For example, `default.md.j2` in your folder changes the note for each profile that uses `default.md.j2`.

A template in your folder can end in `.md.j2` or in `.md`. Obsidian opens only a `.md` file as a note, so use `.md` to edit a template in Obsidian.

### Keep your templates in your vault

To copy the included templates into a folder in your vault and use that folder, run:

```sh
smolscribe templates seed ~/Vault/Templates
```

Each copy loses its `.j2`, so `default.md.j2` becomes `default.md`. smolscribe also copies your templates from the old folder. A file that is in the folder already stays as it is. smolscribe sets `general.templates_dir` to the folder, and changes each profile that uses an included template to the copy. In the app, set **Folder** in Settings, Templates, then select **Seed**. See [Templates](settings.md#templates). See [`smolscribe templates`](cli.md#smolscribe-templates).

smolscribe checks that each profile template exists when it loads the config. If a template does not exist, smolscribe stops with an error before you record.

To start a template of your own, copy the [included template](#the-included-template) on this page into your folder and change it.

## Template engine rules

smolscribe renders each template with these Jinja settings:

| Setting | Value | Effect |
| --- | --- | --- |
| `undefined` | `StrictUndefined` | A value that does not exist is an error. For example, `{{ titel }}` stops the render. Use `{% if value %}` for a value that can be empty. |
| `trim_blocks` | `true` | Jinja removes the first newline after a tag such as `{% if %}` or `{% endfor %}`. |
| `lstrip_blocks` | `true` | Jinja removes the spaces and tabs before a tag at the start of a line. You can indent tags. |
| `keep_trailing_newline` | `true` | The note ends with the newline at the end of the template file. |
| `autoescape` | `false` | smolscribe does not escape HTML characters. The text goes into the note as it is. |

If a render fails, smolscribe writes no note into the vault. The session files keep your transcript, notes and labels, so you can fix the template and write the note again. See [Review a session again](sessions.md#review-a-session-again).

## Values

These are all the values that a template gets.

| Value | Type | Example | Description |
| --- | --- | --- | --- |
| `title` | text | `Sprint planning: Kraken` | The title from the wrap-up screen. If the session has no title, the session id, for example `2026-12-13_140005`. |
| `date` | text | `2026-12-13` | The date when the recording started, in local time, as `YYYY-MM-DD`. |
| `time` | text | `14:00` | The time when the recording started, in local time, as `HH:MM`. |
| `profile` | text or empty | `meeting` | The profile name of the session. Empty if the session has no profile. |
| `duration` | text or empty | `01:00:12` | The length of the recording as `HH:MM:SS`. Empty if smolscribe does not know the length. |
| `participants` | list of text | `["Them", "Paul", "Sam"]` | Each speaker of a transcript line, one time each, in the order in which they first speak. Notes and bookmarks do not add a name. |
| `consent` | text or empty | `2026-12-13T13:59` | The local time when you confirmed consent, as `YYYY-MM-DDTHH:MM`. Empty for a voice note. |
| `summary` | text or empty | `We agreed to ship...` | The Ollama summary from `summary.md`, without spaces at the start and the end. Empty if the session has no summary. See [Summarise a session](summary.md). |
| `key_points` | list of [blocks](#blocks) | | Each note and bookmark of the session, in time order. This list includes the items in `before`. |
| `before` | list of [blocks](#blocks) | | The notes, bookmarks and pauses that come before the first transcript line. |
| `body` | list of [blocks](#blocks) | | The transcript lines, with the notes, bookmarks and pauses in their correct places. |
| `running_note` | [running note](#running-note) or empty | | Empty for a profile with `write = "new"`. For a profile with `write = "append"`, the note name and if the note exists. |

"Empty" means `None`. `{% if value %}` is false for an empty value, an empty text and an empty list.

The speaker names come from the review screen and from the speaker marks. A line with no name gets `general.user_name` on the microphone and `Them` on the call audio. See [Speakers](notes.md#speakers).

## Blocks

A block is one item of `before`, `body` or `key_points`. Each block has these fields:

| Field | Type | Description |
| --- | --- | --- |
| `kind` | text | `line`, `note`, `bookmark` or `paused`. |
| `clock` | text | The session time of the item. `MM:SS` under one hour, for example `05:31`. `HH:MM:SS` from one hour, for example `01:00:05`. |
| `text` | text | For a `line`: the transcript text. For a `note`: the note text. A note can have more than one line. For a `bookmark`: the label. For a `paused` block: empty text. |
| `speaker` | text or empty | For a `line`: the speaker name. Empty for the other kinds. |
| `block_id` | text or empty | For a `note` and a `bookmark`: the Obsidian block ID. Empty for the other kinds. See [Block IDs](#block-ids). |
| `until` | text or empty | For a `paused` block: the `clock` when the recording started again. Empty if the pause went on to the end of the recording, and for the other kinds. |

Use `kind` to pick the output for each block:

```jinja
{% for b in body %}
{% if b.kind == "line" %}
**{{ b.speaker }}** `{{ b.clock }}`: {{ b.text }}
{% elif b.kind in ("note", "bookmark") %}
> {{ b.text }} ^{{ b.block_id }}
{% elif b.until %}
*Paused from {{ b.clock }} to {{ b.until }}.*
{% else %}
*Paused from {{ b.clock }} to the end.*
{% endif %}
{% endfor %}
```

### Block IDs

A block ID lets a link go to one note or bookmark, for example `[[#^t-00-15|00:15]]`. Obsidian finds the block when the ID is on the last line of the block, after `^`.

- The ID is `t-` and the clock with `-` in place of `:`. For example, a note at `00:15` gets `t-00-15`, and a note at `01:00:05` gets `t-01-00-05`.
- If two items have the same clock, the second gets `-2`, the third gets `-3`, and so on. For example, `t-00-15-2`.
- For a profile with `write = "append"`, each ID starts with the session id, with `-` in place of `_`. For example, `2026-12-13-140005-t-00-15`. Thus the IDs of two sessions in one note are different.

An ID has only letters, digits and `-`. Obsidian allows no other characters.

## Running note

`running_note` is empty for a profile with `write = "new"`. For a profile with `write = "append"`, it has these fields:

| Field | Type | Description |
| --- | --- | --- |
| `name` | text | The note name that you gave on the wrap-up screen, for example `Sam`. |
| `appending` | `true` or `false` | `false` when this session creates the note. `true` when the note exists and smolscribe adds this session at the end. |

smolscribe renders the template one time for each write:

- If the note does not exist, smolscribe renders with `appending = false` and creates the note with the output.
- If the note exists, smolscribe renders with `appending = true` and adds the output at the end of the note. If the note does not end with a newline, smolscribe adds one first. smolscribe never changes the text that is already in the note.

Thus a template for an append profile writes the frontmatter only when `appending` is `false`:

```jinja
{% if running_note and not running_note.appending %}
---
title: {{ running_note.name | yaml }}
---
{% endif %}

## {{ date }} {{ time }} {{ title }}
```

Use a lower heading level for the sections of a session in a running note, so that each session is one section of the note. The included template uses `##` for each session and `###` for its sections.

## Filters

A template can use all the [built-in Jinja filters](https://jinja.palletsprojects.com/en/stable/templates/#list-of-builtin-filters), for example `join`, `replace`, `upper` and `length`. smolscribe adds two filters:

| Filter | Input | Output | Use |
| --- | --- | --- | --- |
| `yaml` | text | The text as a YAML string in double quotes. `"` and `\` get a `\` before them. | Put a value in the frontmatter. A title with `:` or `#` stays one value. |
| `quote` | text | Each line of the text with `> ` at the start. An empty line gets `>`. | Put a note with more than one line in an Obsidian callout. |

Examples, with the output after `=>`:

```jinja
title: {{ title | yaml }}
=> title: "Sprint planning: Kraken"

participants: [{{ participants | map("yaml") | join(", ") }}]
=> participants: ["Them", "Paul", "Sam"]

{{ "Line one\nLine two" | quote }}
=> > Line one
=> > Line two

- {{ b.text | replace("\n", " ") }}
=> - Line one Line two
```

## A small template

This template writes a short note with the frontmatter, the summary and the notes and bookmarks, and no transcript. Save it as `brief.md.j2` in your templates folder, then set `template = "brief.md.j2"` in a profile.

```jinja
---
title: {{ title | yaml }}
date: {{ date }}
participants: [{{ participants | map("yaml") | join(", ") }}]
---

# {{ title }}

{% if summary %}
{{ summary }}

{% endif %}
{% for b in key_points %}
- `{{ b.clock }}` {{ b.text | replace("\n", " ") }}
{% endfor %}
```

The output for the session in the next section:

```markdown
---
title: "Sprint planning: Kraken"
date: 2026-12-13
participants: ["Them", "Paul", "Sam", "Alex"]
---

# Sprint planning: Kraken

We agreed to ship Kraken before Friday.

- `00:02` Sam joins late
- `00:15` Check quarterly targets
- `00:15` Kraken deadline
- `01:00:05` Decision on pricing
```

## The included template

This is `default.md.j2`. It writes the frontmatter, the summary, the key points with links, the items before the transcript, and the transcript. Notes and bookmarks are Obsidian callouts with a block ID.

```jinja
--8<-- "src/smolscribe/render/templates/default.md.j2"
```

### Output for a new note

This is the output for a meeting with a title, a summary, two notes, two bookmarks and a pause:

```markdown
--8<-- "tests/render/golden/default.md"
```

### Output for a running note

This is the output for the same session, with a profile with `write = "append"` and the note name `Sam`, when the note does not exist:

```markdown
--8<-- "tests/render/golden/running.md"
```

## Check a template

To see the note before it goes into the vault, use one of these:

- The [Templates screen](settings.md#templates) shows each template with a sample session. The sample session has three speakers, two notes, a bookmark, a pause and a summary. If the template has an error, the screen shows the error and its line. `a` shows the output for a profile with `write = "append"`. `w` writes the output to a new note in a vault folder.
- `smolscribe templates preview TEMPLATE --out FOLDER` writes the output for the sample session to a new note in `FOLDER`. Add `--append` for the output for a profile with `write = "append"`. smolscribe never replaces a file. See [`smolscribe templates`](cli.md#smolscribe-templates).
- `smolscribe process SESSION` transcribes the session again and writes `note.md` in the session folder. It does not change the vault. See [Process a session](processing.md).
- From Python, `smolscribe.render(session, profile)` returns the note as text and writes no file. See [Use smolscribe from Python](config.md#use-smolscribe-from-python).

```python
import smolscribe

session = smolscribe.Session.list()[-1]
print(smolscribe.render(session, "meeting"))
```
