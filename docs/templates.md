# Templates

A template sets the layout of your notes. It is a Markdown file with [Jinja](https://jinja.palletsprojects.com/en/stable/templates/) tags for the title, the transcript and other values. smolscribe includes one template, `default.md.j2`.

To make your own template, copy the default template and change it. This page lists all the values that a template can use.

## Where templates live

Put your templates in `~/.config/smolscribe/templates/`, or in a different folder that you set. A file name must end in `.md.j2` or `.md`. To use a template, set `template` in a [profile](config.md#profiles).

smolscribe looks in your folder first. If your folder has a `default.md.j2`, smolscribe uses it in place of the built-in template.

### Keep your templates in your vault

You can then edit your templates in Obsidian. This command copies the built-in templates into a folder in your vault, and uses that folder:

```sh
smolscribe templates seed ~/Vault/Templates
```

The copies end in `.md`, because Obsidian does not open `.md.j2` files. smolscribe also copies the templates from your old folder, and changes your profiles to use the copies. It does not replace a file. You can also do this in the [settings](settings.md#templates).

## Preview a template

You can see the result of a template before you record a meeting. smolscribe fills the template with a sample session:

- In the app, go to Settings > **Templates**.
- In the terminal, run `smolscribe templates preview brief.md.j2 --out ~/Vault/Previews`. This command writes a new note in that folder. Add `--append` to see two sessions in one note.

## A small template

This template writes the summary, your notes and your bookmarks, but no transcript:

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

The result is this note:

```markdown
---
title: "Sprint planning: Nimbus"
date: 2026-12-13
participants: ["Them", "Paul", "Sam", "Alex"]
---

# Sprint planning: Nimbus

We agreed to ship Nimbus before Friday.

- `00:02` Sam joins late
- `00:15` Check quarterly targets
- `00:15` Nimbus deadline
- `01:00:05` Decision on pricing
```

To use this template, save it as `brief.md.j2` in your templates folder. Then set `template = "brief.md.j2"` in a profile.

## Values

| Value | Type | Example | What it is |
| --- | --- | --- | --- |
| `title` | text | `Sprint planning: Nimbus` | Your title. Without one, the title from Ollama. Without either, the session id. |
| `tags` | list of text | `["nimbus", "pricing"]` | The [tags](summary.md#title-and-tags) from Ollama, without `#`. |
| `date` | text | `2026-12-13` | The day when the session started. |
| `time` | text | `14:00` | The time when the session started. |
| `profile` | text or empty | `meeting` | The name of the profile. |
| `duration` | text or empty | `01:00:12` | The length of the recording. |
| `participants` | list of text | `["Them", "Paul", "Sam"]` | Each speaker, in the order that they first speak. |
| `consent` | text or empty | `2026-12-13T13:59` | The time when you confirmed consent. Empty for a voice note. |
| `summary` | text or empty | `We agreed to ship...` | The summary. |
| `body` | list of [blocks](#blocks) | | The transcript, with your notes, bookmarks and pauses at their times. |
| `before` | list of [blocks](#blocks) | | The notes, bookmarks and pauses before the first line of the transcript. |
| `key_points` | list of [blocks](#blocks) | | All your notes and bookmarks, with the ones in `before`. |
| `running_note` | [running note](#running-note) or empty | | Has a value only when the profile has `write = "append"`. |

An empty value is `None`. Use `{% if summary %}` to check for it. Dates and times are local.

## Blocks

Each item in `body`, `before` and `key_points` is a block:

| Field | What it is |
| --- | --- |
| `kind` | `line`, `note`, `bookmark` or `paused`. |
| `clock` | The session time, for example `05:31`. After the first hour, it has hours, for example `01:00:05`. |
| `text` | The text of the line, note or bookmark. A note can have more than one line. Empty for a pause. |
| `speaker` | The name of the speaker. Only for a `line`. |
| `block_id` | The Obsidian block ID. Only for a `note` or a `bookmark`. |
| `until` | The time when the recording started again. Only for a `paused` block. Empty if the recording did not start again. |

Use `kind` to select the output for each block:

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

With a block ID, you can make a link to one note or bookmark, for example `[[#^t-00-15|00:15]]`. Put `^` and the ID at the end of the last line of the block, so that Obsidian finds it.

The ID comes from the clock. A note at `00:15` gets `t-00-15`. A second note at the same time gets `t-00-15-2`. In a running note, each ID starts with the session id, for example `2026-12-13-140005-t-00-15`. So the IDs of two sessions are different.

## Running note

When a profile [keeps many sessions in one note](config.md#one-note-for-many-sessions), `running_note` has two fields:

| Field | What it is |
| --- | --- |
| `name` | The name of the note, for example `Sam`. |
| `appending` | `false` for the session that makes the note, and `true` for each later session. |

smolscribe adds the output of the template to the end of the note each time. Write the frontmatter only when `appending` is `false`:

```jinja
{% if running_note and not running_note.appending %}
---
title: {{ running_note.name | yaml }}
---
{% endif %}

## {{ date }} {{ time }} {{ title }}
```

Give each session a heading, and use a lower heading level for its sections. The default template uses `##` and `###`.

## Filters

You can use all the [built-in Jinja filters](https://jinja.palletsprojects.com/en/stable/templates/#list-of-builtin-filters). smolscribe adds two filters:

| Filter | What it does |
| --- | --- |
| `yaml` | Puts the text in double quotes for the frontmatter. A title with `:` or `#` stays one value. |
| `quote` | Puts `> ` at the start of each line, for an Obsidian callout with more than one line. |

These examples show the output after `=>`:

```jinja
title: {{ title | yaml }}
=> title: "Sprint planning: Nimbus"

participants: [{{ participants | map("yaml") | join(", ") }}]
=> participants: ["Them", "Paul", "Sam"]

{{ "Line one\nLine two" | quote }}
=> > Line one
=> > Line two

- {{ b.text | replace("\n", " ") }}
=> - Line one Line two
```

## Errors

A value that does not exist is an error, for example `{{ titel }}`. If a template has an error, smolscribe does not write the note, and your session does not change. Correct the template, then [write the note again](sessions.md#review-a-session-again). If a profile names a template that does not exist, smolscribe shows an error when it starts.

smolscribe uses these Jinja settings: `StrictUndefined`, `trim_blocks`, `lstrip_blocks` and `keep_trailing_newline`. `autoescape` is off.

## The default template

```jinja
--8<-- "src/smolscribe/render/templates/default.md.j2"
```

The default template writes this for a new note:

```markdown
--8<-- "tests/render/golden/default.md"
```

With `write = "append"`, it writes this for the first session in a note with the name `Sam`:

```markdown
--8<-- "tests/render/golden/running.md"
```
