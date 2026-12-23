# Command reference

Run `smolscribe --help`, or `smolscribe COMMAND --help`, to see this information in your terminal.

## `smolscribe`

With no command, smolscribe opens the app.

![smolscribe --help](clips/help.svg)

| Option | What it does |
| --- | --- |
| `--version` | Shows the version and exits. |
| `--vault FOLDER` | Uses this vault for this run, not `general.vault`. The config file does not change. The environment variable `SMOLSCRIBE_VAULT` does the same. See [A vault for one run](config.md#a-vault-for-one-run). |
| `--install-completion` | Installs tab completion for your shell. |
| `--show-completion` | Shows the tab completion script for your shell. |

On the start screen:

| Key | What it does |
| --- | --- |
| `m` | Records a meeting. See [Record a session](recording.md). |
| `v` | Records a voice note. |
| `d` | Opens the Doctor screen. See [Doctor and models](doctor.md). |
| `s` | Opens the Models screen. |
| `l` | Opens the sessions list. See [Sessions and audio](sessions.md). |
| `c` | Opens the settings. See [Settings in the app](settings.md). |
| `ctrl+q` | Quits. |

## `smolscribe record`

![smolscribe record --help](clips/record.svg)

Records the microphone and the system audio until you press Ctrl-C. See [Record with a command](recording.md#record-with-a-command).

| Option | What it does |
| --- | --- |
| `--mic-only` | Records a voice note: the microphone only, with no consent questions. |
| `--sessions PATH` | The folder for the session folder. The default is `general.sessions_dir`. |

## `smolscribe process SESSION`

![smolscribe process --help](clips/process.svg)

Transcribes a session, then writes `transcript.jsonl` and `note.md` in the session folder. `SESSION` is a session folder, or a session id in the sessions folder. See [Process a session](processing.md).

| Option | What it does |
| --- | --- |
| `--sessions PATH` | The folder that holds the session folders. The default is `general.sessions_dir`. |
| `--user-name NAME` | Your name for the microphone channel. The default is `general.user_name`. |
| `--replace "FROM=TO"` | Adds a dictionary replacement for this run. Use it again for more replacements. |
| `--summary`, `--no-summary` | Turns the Ollama summary on or off. The default is on when `llm.enabled` and the `summary` of the profile are `true`. |

## `smolscribe summarise SESSION`

![smolscribe summarise --help](clips/summarise.svg)

Writes a summary of a processed session with Ollama, then writes `summary.md` and `note.md` in the session folder. See [Summarise a session](summary.md).

| Option | What it does |
| --- | --- |
| `--sessions PATH` | The folder that holds the session folders. The default is `general.sessions_dir`. |
| `--model NAME` | The Ollama model. The default is `llm.model`. |
| `--num-ctx N` | The context size in tokens. The default is `llm.num_ctx`. |

## `smolscribe doctor`

![smolscribe doctor --help](clips/doctor.svg)

Checks the computer, the audio, the disk, the speech model and Ollama. Exits with code 1 when a check fails. See [Doctor and models](doctor.md).

## `smolscribe upgrade`

![smolscribe upgrade --help](clips/upgrade.svg)

Upgrades smolscribe to the newest version with `uv tool upgrade smolscribe`. It works only when you installed smolscribe with the installer or with `uv tool install`. It does not change your config or your sessions. See [Update](install.md#update).

## `smolscribe templates`

![smolscribe templates seed and preview](clips/templates.svg)

### `smolscribe templates seed FOLDER`

Copies the included templates into `FOLDER`, and sets `general.templates_dir` to `FOLDER`. Each copy loses its `.j2`, so `default.md.j2` becomes `default.md`, and Obsidian opens it as a note. smolscribe also copies your templates from the old templates folder. A file that is in `FOLDER` already stays as it is. A profile that uses an included template changes to the copy.

### `smolscribe templates preview [TEMPLATE]`

Writes a note from `TEMPLATE` with a sample session, so you can see the result before you record. The sample session has three speakers, notes, a bookmark, a pause and a summary. The default `TEMPLATE` is the template of the first profile. smolscribe never replaces a file: the second preview of `default.md` is `default preview 2.md`.

| Option | What it does |
| --- | --- |
| `--out PATH` | The folder for the preview note. The default is the current folder. |
| `--append` | Writes two sample sessions into one note, as a profile with `write = "append"` does. |

## Files

| Path | What it holds |
| --- | --- |
| `~/.config/smolscribe/config.toml` | The [config](config.md). See the [Config reference](config-reference.md). |
| `~/.config/smolscribe/templates/` | Your note templates, if you did not change `general.templates_dir`. |
| `~/.config/smolscribe/prompts/summary.md` | Your summary prompt. |
| `~/.local/share/smolscribe/sessions/` | The [session folders](session-files.md). |
| `~/.cache/huggingface/hub/` | The speech model. |
