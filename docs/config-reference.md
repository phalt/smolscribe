---
hide:
  - navigation
---

# Config reference

Every key in `~/.config/smolscribe/config.toml`. For the full default file, see [Configuration](config.md#the-config-file).

The **Settings** column shows where to find each one [in the app](settings.md). A dash means that you can change the key only in the file.

## Rules

- You can leave out the `[ask]`, `[live]`, `[ui]` and `[mascot]` tables, and these keys: `templates_dir` and `transcript_retention_days` in `[general]`, `voices` in `[asr]`, `title_and_tags` in `[llm]`, and `write` in a profile. smolscribe then uses the default values. If you include `[live]`, set both of its keys.
- The file must have every other table and key.
- If a key is unknown, or a value is not correct, smolscribe stops and shows an error with the name of the key.
- Paths can start with `~`.

## Top level

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `config_version` | whole number | `1` | The version of the file format. Always `1`. |

## `[general]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `user_name` | text, not empty | `"Me"` | General > Name | Your name in the transcript. |
| `vault` | path, not empty | `"~/Vault"` | General > Vault | Your Obsidian vault, or any folder. `--vault` or `SMOLSCRIBE_VAULT` changes it [for one run](config.md#a-vault-for-one-run). |
| `default_folder` | text | `"Meetings/Inbox"` | General > Default folder | Where notes go in the vault when the profile has no folder. It can have [placeholders](notes.md#folders-from-the-date-and-the-title). |
| `sessions_dir` | path, not empty | `"~/.local/share/smolscribe/sessions"` | General > Sessions | The folder for your sessions. |
| `audio_retention_days` | whole number, 0 or more | `7` | General > Delete audio after | How many days to keep the audio after the wrap-up of a session. See [Audio retention](sessions.md#audio-retention). |
| `ask_keep_audio` | `true` or `false` | `true` | General > Ask to keep audio | Show the Audio row on the wrap-up screen, so you can choose to keep the audio. |
| `require_consent` | `true` or `false` | `true` | General > Ask for consent | Ask the [consent questions](privacy.md#consent) before a meeting. `smolscribe record` always asks. |
| `transcript_retention_days` | whole number, 0 or more | `0` | General > Delete text after | Delete the transcript this many days after the note is written. `0` keeps it. See [Transcript retention](sessions.md#transcript-retention). |
| `templates_dir` | path, not empty | `"templates"` | Templates > Folder | Your [templates](templates.md#where-templates-live). A relative path starts in `~/.config/smolscribe/`. |

## `[capture]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `mic_device` | text, not empty | `"default"` | Capture > Mic | The name of the microphone. `default` is the input device in the sound settings of your computer. If the named microphone is not connected, smolscribe uses the default. On Linux, use a name from `pactl list sources short`. |
| `warn_speakers` | `true` or `false` | `true` | Capture > Speaker warning | Show a warning when a meeting starts and the output device is speakers. |

## `[asr]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `backend` | text | `"parakeet-mlx"` | - | The library that runs the speech model. On a Mac: `parakeet-mlx` (default) or `onnx-nemotron`. On Linux: `onnx-parakeet` (default) or `onnx-nemotron`. The Models screen sets it for you. |
| `model` | text, not empty | `"mlx-community/parakeet-tdt-0.6b-v3"` | Transcription > Model | The Hugging Face name of the [speech model](doctor.md#download-a-model). The Models screen sets it for you. The Linux default is `"istupakov/parakeet-tdt-0.6b-v3-onnx"`. |
| `voices` | `true` or `false` | `true` | Transcription > Voices | Split the call into [voices](review.md#voices). This needs the [speaker voices model](doctor.md#speaker-voices). |

## `[ask]`

For [Ask your notes](ask.md). Its answers come from the model in `[llm]`.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `embed_model` | text, not empty | `"embeddinggemma"` | Summary > Ask model | The Ollama embedding model that finds notes for a question. If you change it, smolscribe makes the index again. |

## `[live]`

For [live text](recording.md#live-text) while you record.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `chunk_s` | number, more than 0 | `2.0` | Transcription > Chunk | Seconds between updates. A lower value shows the text sooner, but uses more of the GPU or CPU. |
| `window_s` | number, more than 0 | `12.0` | Transcription > Window | Seconds of audio that each update uses. At least 3 times `chunk_s`. Nemotron ignores it. |

## `[ui]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `theme` | text, the name of a theme | `"catppuccin-mocha"` | General > Theme | The colours of the app: a [built-in theme](themes.md#built-in-themes), or the file name of [your own](themes.md#add-your-own-theme) without `.toml`. |

## `[mascot]`

For [Smol](settings.md#mascot).

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `body` | `"blob"`, `"cat"` or `"octopus"` | `"blob"` | Mascot > Mascot | The shape of Smol. |
| `colour` | one of the values below | `"mauve"` | Mascot > Colour | The colour of Smol. It stays the same in every theme. |
| `size` | `"normal"` or `"mini"` | `"normal"` | Mascot > Size | The size of Smol. |
| `item` | `"none"` or one of the items below | `"none"` | Mascot > Item | What Smol wears. See [Items](settings.md#items). |
| `animate` | `true` or `false` | `true` | Mascot > Animation | Smol moves, and has surprises on the start screen. |
| `recording` | `true` or `false` | `false` | Mascot > Recording screen | Show all of Smol while you record, not only the face in the bottom bar. |

Colours: `mauve`, `pink`, `red`, `peach`, `yellow`, `green`, `teal`, `blue`, `lavender`.

Items: `sprout`, `bow`, `scarf`, `headphones`, `sunglasses`, `party_hat`, `mushroom_cap`, `santa_hat`, `crown`, `wizard_hat`.

## `[dictionary]`

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `terms` | list of text | `[]` | Dictionary > Terms | Names to spell correctly in the summary. They do not change the transcript. |
| `replace` | table of text to text | `{}` | Dictionary > Replacements | Incorrect phrases, and the correct text for each. |

For example:

```toml
[dictionary]
terms = ["Nimbus", "Ollama"]
replace = { "nim bus" = "Nimbus", "oh llama" = "Ollama" }
```

See [Dictionary](notes.md#dictionary) for how replacements work.

## `[llm]`

For [summaries](summary.md) with Ollama.

| Key | Type | Default | Settings | What it does |
| --- | --- | --- | --- | --- |
| `enabled` | `true` or `false` | `false` | Summary > Summary | Write summaries, for profiles with `summary = true`. This needs a `model`. |
| `base_url` | text, not empty | `"http://localhost:11434"` | Summary > Ollama URL | The address of Ollama. |
| `model` | text | `""` | Summary > Model | The Ollama model for summaries and [Ask your notes](ask.md). |
| `num_ctx` | whole number, more than 0 | `32768` | Summary > Context | The [context size](summary.md#long-meetings), in tokens. |
| `prompt_file` | path, not empty | `"prompts/summary.md"` | Summary > Prompt file | The summary prompt. A relative path starts in `~/.config/smolscribe/`. You can edit it on the [Prompt screen](settings.md#prompt). |
| `send_dictionary` | `true` or `false` | `true` | Summary > Send dictionary | Send your dictionary with the prompt, so that the summary spells names correctly. |
| `title_and_tags` | `true` or `false` | `true` | Summary > Title and tags | Suggest a [title and tags](summary.md#title-and-tags) after each summary. |

## `[profiles.NAME]`

One table for each [profile](config.md#profiles), where `NAME` is the name, for example `meeting`. The file must have one profile or more. In the app, go to Settings > Profiles.

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `label` | text, not empty | - | The name that the app shows. |
| `template` | text, not empty | `"default.md.j2"` | The [template](templates.md) for the note. |
| `folder` | text | - | The folder in your vault. If it is empty, smolscribe uses `general.default_folder`. It can have [placeholders](notes.md#folders-from-the-date-and-the-title). |
| `summary` | `true` or `false` | - | Write a summary, when `llm.enabled` is also `true`. |
| `write` | `"new"` or `"append"` | `"new"` | `new` writes a note for each session. `append` keeps [many sessions in one note](config.md#one-note-for-many-sessions). |
