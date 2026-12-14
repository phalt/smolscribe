# Settings in the app

The app has screens for the config, the dictionary and the summary prompt. You can also edit `~/.config/smolscribe/config.toml` by hand. The [Configuration](config.md) page describes each setting.

To open the settings, press `c` on the start screen.

## Settings

![The Settings screen](screens/50-settings.svg)

The sections are on the left. The values of the selected section are on the right. Below the values, a grey line tells you what the selected value does.

| Key | What it does |
| --- | --- |
| `↑` `↓` | Moves to a section or a value. |
| `Enter` or `→` | Moves from a section to its values. On a value, changes the value. |
| `←` | Moves back to the sections. |
| `^s` | Saves the config. |
| `Esc` | Goes back to the start screen. If you have changes that you did not save, smolscribe asks first. |

`Enter` changes a value in one of these ways:

- An on or off value changes to the other value.
- A text or a number opens an input at the bottom of the screen. Press `Enter` to keep the new value.
- A vault folder or a template opens a list. Type to filter the list. For a folder, you can also type a new folder name.
- The theme opens a list of themes. See [Themes](#themes).
- The speech model opens the Models screen. See [Doctor and models](doctor.md).

When you change a value, the top bar shows **Unsaved**. Your changes are not in the file until you press `^s`.

### Save

When you press `^s`, smolscribe does these steps:

1. It checks the config with the same rules that it uses when it reads the file. If a value is not correct, smolscribe shows the error and does not save. For example, `live.window_s` must be at least 3 times `live.chunk_s`.
2. It copies the old file to `config.toml.bak-<date>-<time>`. smolscribe keeps the last 5 backups.
3. It writes the new values into the file. The comments and the order of the file stay the same.

The next recording uses the new config. You do not have to start smolscribe again.

### Themes

![The theme list](screens/57-settings-theme.svg)

In the General section, `Enter` on **Theme** opens a list of themes. When you select a theme, the colours change at once. Press `^s` to keep the theme. If you press `Esc` and discard your changes, the old theme comes back.

| Theme | Look |
| --- | --- |
| Catppuccin Mocha | Dark. This is the default. |
| Catppuccin Macchiato | Dark, a little lighter than Mocha. |
| Catppuccin Frappé | Dark, lighter than Macchiato. |
| Catppuccin Latte | Light. |
| Rosé Pine | Dark. |
| Tokyo Night | Dark. |
| smolscribe classic | Dark, on near-black. This was the first smolscribe look. |

Each theme uses a soft purple from its own palette for the selected item and the key hints.

### Live text

![The Transcription section](screens/51-settings-live.svg)

The Transcription section has the speech model and the live text settings:

- **Chunk** is the number of seconds between two passes of the live text. A lower value shows the text sooner and uses more of the GPU.
- **Window** is the number of seconds of audio that each pass hears again. It must be at least 3 times **Chunk**.

### Summary

![The Ollama model list](screens/52-settings-ollama.svg)

In the Summary section, `Enter` on **Model** gets the list of models from Ollama. Select a model, or type the name of a model. When you select a model, smolscribe also sets **Summary** to on. If Ollama does not answer, smolscribe shows a warning, and you can type the name.

### Profiles

![The Profiles section](screens/53-settings-profiles.svg)

Each profile shows its label and its name in the config. In this section, these keys are also available:

| Key | What it does |
| --- | --- |
| `a` | Adds a profile. Type the label. smolscribe makes the name from the label, for example `Stand-up` gives `stand_up`. |
| `x` | Deletes the profile of the selected value, after a question. The config must have one profile or more. |

## Templates

![The Templates section](screens/70-settings-templates.svg)

**Folder** is your templates folder, `general.templates_dir`. To open the Templates screen, select **Templates** and press `Enter`.

![The Templates screen](screens/71-templates.svg)

The left side lists the templates. An included template that you did not copy has the mark **built-in**. The right side shows the selected template with a sample session. If the template has an error, the right side shows the error and its line.

![A template with an error](screens/73-templates-error.svg)

| Key | What it does |
| --- | --- |
| `a` | Shows the template as a profile with `write = "append"` uses it: two sample sessions in one note. Press `a` again to go back. |
| `w` | Writes the preview to a new note in a vault folder that you pick. smolscribe never replaces a file. |
| `s` | Copies the included templates into a folder that you type, and uses that folder. See [Your templates folder](notes.md#your-templates-folder). |
| `Esc` | Goes back to the settings. |

After `s`, the settings show the new folder and the new profile templates. smolscribe has saved them.

## Dictionary

![The Dictionary screen](screens/54-dictionary.svg)

To open the dictionary, select **Dictionary** in the settings and press `Enter`.

- **Terms** are names that the speech model must expect.
- **Replacements** are phrases that smolscribe changes in the transcript. smolscribe shows the phrase that it hears, then the correct text.

A replacement with a source of one word gets the mark **⚠ one word**. smolscribe replaces that word in all of the transcript. For example, `crack` to `Kraken` also changes "crack the code". Use a phrase if you can. For the rules of a replacement, see [Dictionary](notes.md#dictionary).

Type a sentence in **Test**. The line below it shows the sentence after the replacements. The replaced text has the accent colour.

| Key | What it does |
| --- | --- |
| `Tab` | Moves between Terms, Replacements and Test. |
| `Enter` | Changes the selected term or replacement. |
| `a` | Adds a term or a replacement. Type a replacement as `heard = correct`, for example `crack end = Kraken`. |
| `x` | Deletes the selected term or replacement. |
| `^s` | Saves the config and goes back to the settings. |
| `Esc` | Goes back to the settings. Your changes stay there until you save or discard them. |

## Prompt

![The Prompt screen](screens/56-prompt.svg)

To edit the summary prompt, select **Prompt** in the settings and press `Enter`. The top bar shows the prompt file. It is `~/.config/smolscribe/prompts/summary.md` if you did not change `llm.prompt_file`.

The left side is the prompt. If the prompt file does not exist, it shows the prompt that smolscribe includes. The right side shows the message that smolscribe sends to Ollama with the prompt. The message comes from your newest session that has a transcript. If no session has a transcript, the right side says **No session with a transcript**.

| Key | What it does |
| --- | --- |
| `Tab` | Moves between the prompt and the preview. |
| `^s` | Saves the prompt file. smolscribe copies the old file to `summary.md.bak-<date>-<time>` first. |
| `Esc` | Goes back to the settings. If you have changes that you did not save, smolscribe asks first. |
