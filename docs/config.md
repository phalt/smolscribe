# Configuration

smolscribe reads its settings from `~/.config/smolscribe/config.toml`. If the file does not exist, smolscribe uses its default settings. This page shows the default file and tells you how to add a profile and how smolscribe saves the file. For each key, see the [Config reference](config-reference.md). To change the settings in the app, see [Settings in the app](settings.md).

## The config file

This is the default file. To change a setting, copy this file to `~/.config/smolscribe/config.toml` and edit it.

```toml
config_version = 1

[general]
user_name = "Me"
vault = "~/Vault"
default_folder = "Meetings/Inbox"
sessions_dir = "~/.local/share/smolscribe/sessions"
audio_retention_days = 7
ask_keep_audio = true
require_consent = true
templates_dir = "templates"

[capture]
mic_device = "default"
warn_speakers = true

[asr]
backend = "parakeet-mlx"
model = "mlx-community/parakeet-tdt-0.6b-v3"

[dictionary]
terms = []
replace = {}

[llm]
enabled = false
base_url = "http://localhost:11434"
model = ""
num_ctx = 32768
prompt_file = "prompts/summary.md"
send_dictionary = true

[live]
chunk_s = 2.0
window_s = 12.0

[ui]
theme = "catppuccin-mocha"

[profiles.meeting]
label = "Meeting"
template = "default.md.j2"
folder = "Meetings/Inbox"
summary = true
write = "new"

[profiles.voice_note]
label = "Voice note"
template = "default.md.j2"
folder = "Voice notes"
summary = false
write = "new"
```

The file must have each key in this example. The exceptions are `general.templates_dir`, the `[live]` table and the `[ui]` table: a file without one of them gets the values above. smolscribe stops with an error if a key is missing, if a key has the wrong type, or if the file has a key that smolscribe does not know. The error gives the file, the table, the key and the reason. For example:

```text
~/.config/smolscribe/config.toml [general]: 'user_name' must be a string, got int
```

## Settings

The [Config reference](config-reference.md) gives the type, the default value and the Settings screen row of each key.

!!! note "Pre-alpha"
    The `[capture]` settings have no effect yet. smolscribe always records the macOS input device.

smolscribe writes `~` back to the file as `~`. It does not write your home folder in its place.

## Profiles

A profile is a type of session, for example a meeting or a voice note. Each profile has a table in `[profiles]`. The table name is the profile name.

| Key | What it does |
| --- | --- |
| `label` | The name that smolscribe shows. |
| `template` | The template file for the note. |
| `folder` | The vault folder for the note. |
| `summary` | If `true`, smolscribe makes a summary for this profile. |
| `write` | `new` writes a new note for each session. `append` adds each session to the end of one note. If you leave out `write`, smolscribe uses `new`. |

To add a profile, add a table. This example adds a standup profile with its own template:

```toml
[profiles.standup]
label = "Standup"
template = "standup.md.j2"
folder = "Meetings/Standups"
summary = false
```

Then put `standup.md.j2` in your templates folder, `general.templates_dir`. smolscribe looks for a template in that folder first. If the template is not there, smolscribe uses the template that it includes. A template with the same name as an included template replaces the included template. For the values that a template can use, see [Templates](notes.md#templates).

### One note for many sessions

Some sessions repeat, for example a 1:1 with the same person each week. To keep all of these sessions in one note, set `write = "append"`:

```toml
[profiles.one_on_one]
label = "1:1"
template = "default.md.j2"
folder = "1-1s"
summary = true
write = "append"
```

When you write a session, you give the note name, for example `Sam`. If `1-1s/Sam.md` does not exist, smolscribe creates it. If it exists, smolscribe adds the session at the end of the note. smolscribe never changes the text that is already in the note, so your edits stay.

The default template writes the frontmatter only when it creates the note. Each session gets a heading with its date, time and title, for example `## 2026-12-13 14:00 Sprint planning`. The sections of the session use `###` headings. Each block ID starts with the session id, for example `^2026-12-13-140005-t-00-15`, so a link goes to the correct session.

If you write the same session two times, the note has that session two times.

smolscribe checks each template when it loads the config. If a profile names a template that does not exist, smolscribe stops with an error before you record.

## Saving

A program can change the config with `smolscribe.config.save()`. The [Settings screen](settings.md) uses it too. When smolscribe saves the file:

- It changes only the values that are different. Your comments stay in the file.
- It checks the new file with the same rules as a load. If the check fails, smolscribe does not change the file.
- It copies the old file to `config.toml.bak-YYYYMMDD-HHMMSS` first. smolscribe keeps the last 5 copies and deletes older copies.

## Use smolscribe from Python

You can use smolscribe as a Python library. These names are the public API:

```python
import smolscribe

config = smolscribe.config.load()
sessions = smolscribe.Session.list()
note = smolscribe.render(sessions[-1], "meeting")
```

- `smolscribe.config.load()` and `smolscribe.config.save(config)` read and write the config file.
- `smolscribe.Session` has `create`, `open` and `list`. `list` uses `general.sessions_dir` when you do not give a folder.
- `smolscribe.render(session, profile)` returns the Markdown note for a session that has a transcript. It uses the template of the profile and your `user_name`. If you do not give a profile, smolscribe uses the profile in `meta.toml`. If `meta.toml` has no profile, a session with consent uses `meeting`, and a session without consent uses `voice_note`.
- `smolscribe.write(session, profile, name=None)` writes the note into your vault and returns its path. A profile with `write = "append"` needs `name`.
- `smolscribe.Transcriber` is the interface of a speech model adapter.
- `smolscribe.Utterance` is one line of the transcript.

All other modules are internal. They can change in each version.
