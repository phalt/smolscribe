# Configuration

smolscribe reads its settings from `~/.config/smolscribe/config.toml`. If the file does not exist, smolscribe uses its default settings. This page tells you what each setting does, how to add a profile, and how smolscribe saves the file. To change the settings in the app, see [Settings in the app](settings.md).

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

| Setting | What it does |
| --- | --- |
| `general.user_name` | Your name in the transcript. smolscribe uses it for the microphone channel. |
| `general.vault` | The folder of your Obsidian vault. |
| `general.default_folder` | The vault folder for a note when you do not choose a folder. |
| `general.sessions_dir` | The folder for the session folders. |
| `general.audio_retention_days` | The number of days that smolscribe keeps the audio of a processed session. |
| `general.ask_keep_audio` | If `true`, smolscribe asks if you want to keep the audio after each session. |
| `general.require_consent` | If `true`, smolscribe asks the consent questions before a meeting records. |
| `general.templates_dir` | The folder for your note templates. A relative path starts in `~/.config/smolscribe/`. See [Your templates folder](notes.md#your-templates-folder). |
| `capture.mic_device` | The microphone. `default` is the macOS input device. |
| `capture.warn_speakers` | If `true`, smolscribe shows a warning when you record a meeting through speakers. |
| `asr.backend` | The speech model library. v1 has `parakeet-mlx` only. Other values are an error. |
| `asr.model` | The speech model on Hugging Face. |
| `dictionary.terms` | Names that the speech model must expect. See [Dictionary](notes.md#dictionary). |
| `dictionary.replace` | Phrases that smolscribe replaces in the transcript. See [Dictionary](notes.md#dictionary). |
| `llm.enabled` | If `true`, smolscribe makes a summary with Ollama. `llm.model` must then have a model name. See [Summarise a session](summary.md). |
| `llm.base_url` | The Ollama address. |
| `llm.model` | The Ollama model for the summary. |
| `llm.num_ctx` | The maximum prompt size in tokens. smolscribe sends this value with each request. |
| `llm.prompt_file` | The summary prompt. A relative path starts in `~/.config/smolscribe/`. |
| `llm.send_dictionary` | If `true`, the summary prompt includes the dictionary terms. |
| `live.chunk_s` | The seconds between two passes of the live text. A lower value shows text sooner and uses more of the GPU. |
| `live.window_s` | The seconds of audio that each live pass hears. It must be at least 3 times `live.chunk_s`. |
| `ui.theme` | The colours of the app: `catppuccin-mocha`, `catppuccin-macchiato`, `catppuccin-frappe`, `catppuccin-latte`, `rose-pine`, `tokyo-night` or `classic`. See [Themes](settings.md#themes). |

!!! note "Pre-alpha"
    `smolscribe record`, `smolscribe process`, `smolscribe summarise` and the app use the `[general]` settings, the `[asr]` settings, the `[dictionary]` settings, the `[live]` settings, the `[ui]` settings, the `[llm]` settings and the profiles now. The app does not delete old audio yet. The other settings have no effect yet.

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

A program can change the config with `smolscribe.config.save()`. The settings screen will use it too. When smolscribe saves the file:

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
