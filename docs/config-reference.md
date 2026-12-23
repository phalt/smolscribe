---
hide:
  - navigation
---

# Config reference

This page lists each key in `~/.config/smolscribe/config.toml`. For the full default file, how to add a profile and how smolscribe saves the file, see [Configuration](config.md).

Each table gives the type, the default value and the row on the [Settings screen](settings.md). A dash in the Settings column means that you edit the key in the file only.

## Rules

- The file must have each table and each key on this page. The exceptions are `general.templates_dir`, the `[live]`, `[ui]` and `[mascot]` tables, and the `write` key of a profile. If one of them is missing, smolscribe uses the default value.
- smolscribe stops with an error if a key is missing, if a key has the wrong type, if a value is not correct, or if the file has a key that smolscribe does not know.
- A text value marked "not empty" must have a character that is not a space.
- A path can start with `~`. smolscribe writes `~` back to the file as `~`.

## Top level

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `config_version` | whole number | `1` | The version of the file format. It must be `1`. |

## `[general]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `user_name` | text, not empty | `"Me"` | General > Name | Your name in the transcript. smolscribe uses it for the microphone channel. |
| `vault` | path, not empty | `"~/Vault"` | General > Vault | The folder of your Obsidian vault. `--vault` or `SMOLSCRIBE_VAULT` changes it for one run. |
| `default_folder` | text | `"Meetings/Inbox"` | General > Default folder | The vault folder for a note when the profile has an empty `folder`. It can have [placeholders](notes.md#folders-from-the-date-and-the-title). |
| `sessions_dir` | path, not empty | `"~/.local/share/smolscribe/sessions"` | General > Sessions | The folder for the session folders. |
| `audio_retention_days` | whole number, 0 or more | `7` | General > Delete audio after | The number of days that smolscribe keeps the audio of a processed session. See [Audio retention](sessions.md#audio-retention). |
| `ask_keep_audio` | `true` or `false` | `true` | General > Ask to keep audio | If `true`, the wrap-up screen asks if you want to keep the audio. |
| `require_consent` | `true` or `false` | `true` | General > Ask for consent | If `true`, smolscribe asks the consent questions before a meeting records. |
| `transcript_retention_days` | whole number, 0 or more | `0` | General > Delete text after | smolscribe deletes the transcript files of a session this number of days after it writes the note. `0` keeps them. A file without this key gets the default. See [Transcript retention](sessions.md#transcript-retention). |
| `templates_dir` | path, not empty | `"templates"` | Templates > Folder | The folder for your note templates. A relative path starts in `~/.config/smolscribe/`. A file without this key gets the default. See [Where templates live](templates.md#where-templates-live). |

## `[capture]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `mic_device` | text, not empty | `"default"` | Capture > Mic | The name of the microphone, as macOS shows it. `default` is the macOS input device. If the named microphone is not connected, smolscribe records the macOS input device and shows a warning. On Linux, the name is a PulseAudio source from `pactl list sources short`, and `default` is the default source. |
| `warn_speakers` | `true` or `false` | `true` | Capture > Speaker warning | If `true`, smolscribe shows a warning when a meeting starts and the macOS output device is speakers. Then the microphone hears the call, and the transcript has the call twice. smolscribe finds speakers by the device name, for example "MacBook Pro Speakers". On Linux, smolscribe reads the active port of the default output device, for example `analog-output-speaker`. |

## `[asr]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `backend` | text | `"parakeet-mlx"` | - | The speech model library. On a Mac, use `parakeet-mlx` or `onnx-nemotron`. On Linux, use `onnx-parakeet`, which is the default there, or `onnx-nemotron`. Other values are an error. The Models screen sets this key when you pick a model. |
| `model` | text, not empty | `"mlx-community/parakeet-tdt-0.6b-v3"` | Transcription > Model | The speech model on Hugging Face. The Models screen sets this key when you download a model. The default on Linux is `"istupakov/parakeet-tdt-0.6b-v3-onnx"`. See [Doctor and models](doctor.md). |
| `voices` | true or false | `true` | Transcription > Voices | `true`: after the transcript, smolscribe splits the call into voices. It needs the [speaker voices model](doctor.md#speaker-voices). `false`: no split. See [Voices](review.md#voices). |

## `[ask]`

[Ask your notes](ask.md). The answers use `llm.base_url` and `llm.model`. A config without this table gets the default.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `embed_model` | text, not empty | `"embeddinggemma"` | Summary > Ask model | The Ollama embedding model that finds the notes for a question. When you change it, smolscribe makes the index again. |

## `[live]`

The live text on the recording screen. If the table is missing, smolscribe uses the default values.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `chunk_s` | number, more than 0 | `2.0` | Transcription > Chunk | The seconds between two passes of the live text. A lower value shows text sooner and uses more of the GPU. On Linux, it uses more of the CPU. See [CPU and memory](linux.md#cpu-and-memory). |
| `window_s` | number, more than 0 | `12.0` | Transcription > Window | The seconds of audio that each pass hears. It must be at least 3 times `chunk_s`, so that two passes hear each word. |

## `[ui]`

If the table or the key is missing, smolscribe uses the default value.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `theme` | text, the name of a theme | `"catppuccin-mocha"` | General > Theme | The colours of the app. See [Themes](themes.md). |

The values are `catppuccin-mocha`, `catppuccin-macchiato`, `catppuccin-frappe`, `catppuccin-latte`, `rose-pine`, `tokyo-night`, `classic`, and the name of each file in `~/.config/smolscribe/themes/` without `.toml`. If smolscribe cannot find or read the theme, it uses `catppuccin-mocha` and shows an error. See [Add your own theme](themes.md#add-your-own-theme).

## `[mascot]`

Smol, the mascot. If the table or a key is missing, smolscribe uses the default value.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `body` | `"blob"`, `"cat"` or `"octopus"` | `"blob"` | Mascot > Mascot | The shape of Smol. |
| `colour` | one of the values below | `"mauve"` | Mascot > Colour | The colour of Smol. It is the same in every theme. |
| `size` | `"normal"` or `"mini"` | `"normal"` | Mascot > Size | The size of Smol in the corner of a screen. |
| `item` | `"none"` or one of the items below | `"none"` | Mascot > Item | What Smol wears. See [Items](settings.md#items). |
| `animate` | true or false | `true` | Mascot > Animation | `false`: Smol does not move, and has no surprises on the start screen. |
| `recording` | true or false | `false` | Mascot > Recording screen | `true`: Smol sits in the corner of the recording screen. `false`: the recording screen shows only the face in the bottom bar. |

The colours are the Catppuccin Mocha colours `mauve`, `pink`, `red`, `peach`, `yellow`, `green`, `teal`, `blue` and `lavender`.

The items are `sprout`, `bow`, `scarf`, `headphones`, `sunglasses`, `party_hat`, `mushroom_cap`, `santa_hat`, `crown` and `wizard_hat`.

## `[dictionary]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `terms` | list of text | `[]` | Dictionary > Terms | Names that the speech model must expect. |
| `replace` | table of text to text | `{}` | Dictionary > Replacements | Phrases that smolscribe replaces in the transcript. The key is the phrase that smolscribe hears. The value is the correct text. A key must not be empty. |

For example:

```toml
[dictionary]
terms = ["Nimbus", "Ollama"]
replace = { "nim bus" = "Nimbus", "oh llama" = "Ollama" }
```

For the rules of a replacement, see [Dictionary](notes.md#dictionary).

## `[llm]`

The summary with Ollama. See [Summarise a session](summary.md).

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `enabled` | `true` or `false` | `false` | Summary > Summary | If `true`, smolscribe makes a summary for a profile with `summary = true`. `model` must then have a model name. |
| `base_url` | text, not empty | `"http://localhost:11434"` | Summary > Ollama URL | The Ollama address. |
| `model` | text | `""` | Summary > Model | The Ollama model for the summary. |
| `num_ctx` | whole number, more than 0 | `32768` | Summary > Context | The maximum prompt size in tokens. smolscribe sends this value with each request. |
| `prompt_file` | path, not empty | `"prompts/summary.md"` | Summary > Prompt file | The summary prompt. A relative path starts in `~/.config/smolscribe/`. Edit the prompt on the [Prompt screen](settings.md#prompt). |
| `send_dictionary` | `true` or `false` | `true` | Summary > Send dictionary | If `true`, the prompt includes the dictionary terms and the replacement values. |
| `title_and_tags` | `true` or `false` | `true` | Summary > Title and tags | If `true`, Ollama suggests tags and a title after each summary. A title that you typed wins. See [Title and tags](summary.md#title-and-tags). |

## `[profiles.NAME]`

Each profile is a table in `[profiles]`. `NAME` is the profile name, for example `meeting`. The file must have one profile or more. The default file has `meeting` and `voice_note`.

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `label` | text, not empty | - | The name that smolscribe shows. |
| `template` | text, not empty | `"default.md.j2"` | The template file for the note. smolscribe looks in `general.templates_dir` first. See [Templates](templates.md). |
| `folder` | text | - | The vault folder for the note. If it is empty, smolscribe uses `general.default_folder`. It can have placeholders, for example `Meetings/{{ date }}`. See [Folders from the date and the title](notes.md#folders-from-the-date-and-the-title). |
| `summary` | `true` or `false` | - | If `true` and `llm.enabled` is `true`, smolscribe makes a summary for this profile. |
| `write` | `"new"` or `"append"` | `"new"` | `new` writes a new note for each session. `append` adds each session to the end of one note. See [One note for many sessions](config.md#one-note-for-many-sessions). |

Edit a profile in the Profiles section of the Settings screen. See [Profiles](settings.md#profiles).

## Other files

| Path | What it holds |
| --- | --- |
| `~/.config/smolscribe/config.toml.bak-YYYYMMDD-HHMMSS` | A backup that smolscribe makes before each save. smolscribe keeps the last 5. |
| `~/.config/smolscribe/templates/` | Your note templates, if you did not change `general.templates_dir`. |
| `~/.config/smolscribe/prompts/summary.md` | Your summary prompt, if you changed it. |
