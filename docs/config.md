# Configuration

You can change most settings [in the app](settings.md). smolscribe keeps them in `~/.config/smolscribe/config.toml`, and you can also edit that file by hand. The [config reference](config-reference.md) describes each key.

## Profiles

A profile is a type of session. smolscribe has two profiles, `meeting` and `voice_note`. Add your own profile to give a type of meeting its own folder, template or summary setting. Do this in Settings > **Profiles**, or in the config:

```toml
[profiles.standup]
label = "Standup"
template = "standup.md.j2"
folder = "Meetings/Standups"
summary = false
```

Put `standup.md.j2` in your [templates folder](templates.md#where-templates-live). To use the default layout, set `default.md.j2`.

### One note for many sessions

You can keep all the sessions of a repeated meeting in one note, for example a 1:1 each week. Set `write = "append"`:

```toml
[profiles.one_on_one]
label = "1:1"
template = "default.md.j2"
folder = "1-1s"
summary = true
write = "append"
```

On the wrap-up screen, select the note, for example `Sam`. The first session makes `1-1s/Sam.md`. smolscribe adds each later session to the end of that note, below a heading with the date and the title. It never changes the text that is already in the note.

If you write the same session two times, the note has that session two times.

## A vault for one run

To use a different vault and keep your config, give the folder:

```sh
smolscribe --vault ~/Obsidian/Work
```

The environment variable `SMOLSCRIBE_VAULT` does the same. The [Obsidian plugin](obsidian.md) uses it to open smolscribe on the vault that Obsidian has open.

The folder must exist. If you change **Vault** in Settings during that run, smolscribe saves your new value to the config.

## The config file

You can start without a config file. smolscribe then uses these defaults:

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
transcript_retention_days = 0

[capture]
mic_device = "default"
warn_speakers = true

[asr]
backend = "parakeet-mlx"
model = "mlx-community/parakeet-tdt-0.6b-v3"
voices = true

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
title_and_tags = true

[ask]
embed_model = "embeddinggemma"

[live]
chunk_s = 2.0
window_s = 12.0

[ui]
theme = "catppuccin-mocha"

[mascot]
body = "blob"
colour = "mauve"
size = "normal"
item = "none"
animate = true
recording = false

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

On Linux, `[asr]` uses `backend = "onnx-parakeet"` and `model = "istupakov/parakeet-tdt-0.6b-v3-onnx"`.

If you write the file by hand, start with this one, because [most keys are necessary](config-reference.md#rules). smolscribe checks the file when it starts. If there is an error, smolscribe stops and shows it:

```text
~/.config/smolscribe/config.toml [general]: 'user_name' must be a string, got int
```

When the app saves your settings, it keeps your comments. It first copies the old file to `config.toml.bak-YYYYMMDD-HHMMSS`, and keeps the last 5 copies.
