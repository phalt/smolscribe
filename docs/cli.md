# Command reference

Add `--help` to any command to see its options in your terminal.

## `smolscribe`

Opens the app.

![smolscribe --help](clips/help.svg)

| Option | What it does |
| --- | --- |
| `--version` | Show the version. |
| `--vault FOLDER` | Use a [different vault](config.md#a-vault-for-one-run) for this run. |
| `--install-completion` | Set up tab completion for your shell. |
| `--show-completion` | Print the tab completion script. |

Keys on the start screen:

| Key | What it does |
| --- | --- |
| `m` | [Record](recording.md) a meeting. |
| `v` | Record a voice note. |
| `l` | Open your [sessions](sessions.md). |
| `a` | [Ask your notes](ask.md) a question. |
| `s` | Download or switch [speech models](doctor.md#download-a-model). |
| `d` | Run [doctor](doctor.md). |
| `c` | Open the [settings](settings.md). |
| `ctrl+q` | Quit. |

## `smolscribe record`

Records until you press `ctrl+c`. See [Record with a command](recording.md#record-with-a-command).

![smolscribe record --help](clips/record.svg)

| Option | What it does |
| --- | --- |
| `--mic-only` | Record a voice note: only your microphone, and no consent questions. |
| `--sessions PATH` | Save the session in this folder. The default is `general.sessions_dir`. |

## `smolscribe process SESSION`

Transcribes a session and writes `note.md` in its folder. `SESSION` is a session id or the path of a session folder. See [Process a session](processing.md).

![smolscribe process --help](clips/process.svg)

| Option | What it does |
| --- | --- |
| `--sessions PATH` | Look for the session in this folder. The default is `general.sessions_dir`. |
| `--user-name NAME` | Your name in the transcript. The default is `general.user_name`. |
| `--replace "FROM=TO"` | Add a dictionary replacement for this run. Repeat it for more. |
| `--summary`, `--no-summary` | Turn the summary on or off. The default is on when both `llm.enabled` and the profile's `summary` are `true`. |

## `smolscribe summarise SESSION`

Writes a new [summary](summary.md) and note for a session that has a transcript.

![smolscribe summarise --help](clips/summarise.svg)

| Option | What it does |
| --- | --- |
| `--sessions PATH` | Look for the session in this folder. The default is `general.sessions_dir`. |
| `--model NAME` | The Ollama model. The default is `llm.model`. |
| `--num-ctx N` | The context size in tokens. The default is `llm.num_ctx`. |

## `smolscribe doctor`

[Checks your computer](doctor.md) and shows how to correct each problem. Exits with code 1 if a check fails.

![smolscribe doctor --help](clips/doctor.svg)

## `smolscribe upgrade`

Installs the newest version. This command works only if you installed smolscribe with the installer or with `uv tool install`. See [Update](install.md#update).

![smolscribe upgrade --help](clips/upgrade.svg)

## `smolscribe templates`

![smolscribe templates seed and preview](clips/templates.svg)

### `smolscribe templates seed FOLDER`

Copies the built-in templates and your own templates into `FOLDER`, and uses that folder. It does not replace a file. See [Keep your templates in your vault](templates.md#keep-your-templates-in-your-vault).

### `smolscribe templates preview [TEMPLATE]`

Writes a note with a sample session, so you can see the result of a template before you record. Without `TEMPLATE`, it uses the template of your first profile. It never replaces a file.

| Option | What it does |
| --- | --- |
| `--out PATH` | Where to write the note. The default is the current folder. |
| `--append` | Write two sample sessions into one note, for a profile with `write = "append"`. |

## Files

| Path | What it holds |
| --- | --- |
| `~/.config/smolscribe/config.toml` | The [config](config.md). See the [Config reference](config-reference.md). |
| `~/.config/smolscribe/templates/` | Your note templates, if you did not change `general.templates_dir`. |
| `~/.config/smolscribe/prompts/summary.md` | Your summary prompt, if you changed it. |
| `~/.local/share/smolscribe/sessions/` | The [session folders](session-files.md). |
| `~/.config/smolscribe/themes/` | Your [themes](themes.md#add-your-own-theme). |
| `~/.cache/huggingface/hub/` | The speech models. |
