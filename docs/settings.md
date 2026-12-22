# Settings in the app

The app has screens for the config, the dictionary and the summary prompt. You can also edit `~/.config/smolscribe/config.toml` by hand. The [Config reference](config-reference.md) describes each setting.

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
- A path opens the same input. Press `Tab` to complete the name of a folder on your computer. Press `Tab` again to go into the folder. A relative path starts in `~/.config/smolscribe/`.
- A vault folder or a template opens a list. Type to filter the list. For a folder, you can also type a new folder name.
- The theme opens a list of themes. See [Themes](themes.md).
- The mascot and its colour open a list. See [Mascot](#mascot).
- The microphone opens a list of the connected microphones. See [Microphone](#microphone).
- The speech model opens the Models screen. See [Doctor and models](doctor.md).

When you change a value, the top bar shows **Unsaved**. Your changes are not in the file until you press `^s`.

### Save

When you press `^s`, smolscribe does these steps:

1. It checks the config with the same rules that it uses when it reads the file. If a value is not correct, smolscribe shows the error and does not save. For example, `live.window_s` must be at least 3 times `live.chunk_s`.
2. It copies the old file to `config.toml.bak-<date>-<time>`. smolscribe keeps the last 5 backups.
3. It writes the new values into the file. The comments and the order of the file stay the same.

The next recording uses the new config. You do not have to start smolscribe again.

### Microphone

In the Capture section, `Enter` on **Mic** opens a list of the microphones. **Default** is the macOS input device. On Linux, the list shows the names of the PulseAudio sources, and **Default** is the default source. Press `^s` to keep the microphone. The next recording uses it.

![The microphone list](screens/59-settings-mic.svg)

smolscribe reads the list of microphones when it starts. If you connect a microphone while smolscribe runs, quit smolscribe and start it again to see the microphone in the list.

### Themes

In the General section, `Enter` on **Theme** opens a list of themes. When you select a theme, the colours change at once. Press `^s` to keep the theme. The list also has your own themes. See [Add your own theme](themes.md#add-your-own-theme).

### Mascot

![The Mascot section with the cat in peach](screens/84-settings-mascot-cat.svg)

The Mascot section changes Smol. Below the values, Smol shows each change at once. Press `^s` to keep the change.

| Row | Values |
| --- | --- |
| Mascot | Blob, Cat or Octopus. `Enter` opens a list. |
| Colour | A Catppuccin Mocha colour. `Enter` opens a list. |
| Size | Normal or Mini. Mini is half the height. |
| Item | What Smol wears. `Enter` opens the list of [items](#items). A Mini Smol wears nothing. |
| Animation | On or Off. Off: Smol does not move, and has no surprises on the start screen. |
| Recording screen | Face: the recording screen shows only the small face in the bottom bar. Full: Smol also sits in the bottom-right corner. |

For the config keys, see [Config reference](config-reference.md#mascot).

#### Items

Smol can find an item in a session. When the app writes the note, about 1 session in 4 gives an item, and the written screen shows it.

![The written screen after Smol finds a wizard hat](screens/114-written-find.svg)

There are 10 items. Some are rare. A session gives one item at most, and Smol does not find the same item twice. The list in Settings shows the items that Smol found, and `???` for the others. Select an item, then press `^s`.

![The list of items](screens/113-settings-mascot-items.svg)

smolscribe calculates the item from the session name, the words of the session and the items that Smol already has. smolscribe keeps the name of the item, the session and the date in [`smol-finds.jsonl`](session-files.md). It does not keep the words there.

### Live text

![The Transcription section](screens/51-settings-live.svg)

The Transcription section has the speech model, the voice split and the live text settings:

- **Voices** turns the voice split on or off. When it is on and the [speaker voices model](doctor.md#speaker-voices) is on your computer, processing splits the call into voices. See [Voices](review.md#voices).

- **Chunk** is the number of seconds between two passes of the live text. A lower value shows the text sooner and uses more of the GPU. On Linux, it uses more of the CPU.
- **Window** is the number of seconds of audio that each pass hears again. It must be at least 3 times **Chunk**.

### Summary

![The Ollama model list](screens/52-settings-ollama.svg)

In the Summary section, `Enter` on **Model** gets the list of models from Ollama. Select a model, or type the name of a model. When you select a model, smolscribe also sets **Summary** to on. If Ollama does not answer, smolscribe shows a warning, and you can type the name.

**Ask model** is the embedding model for [Ask your notes](ask.md). `Enter` gets the same list from Ollama.

### Profiles

![The Profiles section](screens/53-settings-profiles.svg)

Each profile shows its label and its name in the config. In this section, these keys are also available:

| Key | What it does |
| --- | --- |
| `a` | Adds a profile. Type the label. smolscribe makes the name from the label, for example `Stand-up` gives `stand_up`. |
| `x` | Deletes the profile of the selected value, after a question. The config must have one profile or more. |

## Templates

![The Templates section](screens/70-settings-templates.svg)

**Folder** is your templates folder, `general.templates_dir`. Press `Tab` to complete a folder name.

![Tab completes a folder](screens/77-settings-path.svg)

**Seed** copies the included templates into **Folder**, after a question. A file that is in the folder already stays as it is. smolscribe then saves the folder in the config, and changes each profile that uses an included template to the copy. See [Where templates live](templates.md#where-templates-live).

![The seed question](screens/76-settings-seed.svg)

To open the Templates screen, select **Templates** and press `Enter`.

![The Templates screen](screens/71-templates.svg)

The left side lists the templates. An included template that you did not copy has the mark **built-in**. The right side shows the selected template with a sample session. If the template has an error, the right side shows the error and its line.

![A template with an error](screens/73-templates-error.svg)

| Key | What it does |
| --- | --- |
| `a` | Shows the template as a profile with `write = "append"` uses it: two sample sessions in one note. Press `a` again to go back. |
| `w` | Writes the preview to a new note in a vault folder that you pick. smolscribe never replaces a file. |
| `s` | Copies the included templates into a folder that you type, and uses that folder. The input shows **Folder**, or `Templates` in your vault if you did not set **Folder**. See [Where templates live](templates.md#where-templates-live). |
| `Esc` | Goes back to the settings. |

After `s`, the settings show the new folder and the new profile templates. smolscribe has saved them.

## Dictionary

![The Dictionary screen](screens/54-dictionary.svg)

To open the dictionary, select **Dictionary** in the settings and press `Enter`.

- **Terms** are names that the speech model must expect.
- **Replacements** are phrases that smolscribe changes in the transcript. smolscribe shows the phrase that it hears, then the correct text.

A replacement with a source of one word gets the mark **⚠ one word**. smolscribe replaces that word in all of the transcript. For example, `bus` to `Nimbus` also changes "take the bus". Use a phrase if you can. For the rules of a replacement, see [Dictionary](notes.md#dictionary).

You can also add a replacement when you edit a line on the review screen. See [Add words to the dictionary](review.md#add-words-to-the-dictionary).

Type a sentence in **Test**. The line below it shows the sentence after the replacements. The replaced text has the accent colour.

| Key | What it does |
| --- | --- |
| `Tab` | Moves between Terms, Replacements and Test. |
| `Enter` | Changes the selected term or replacement. |
| `a` | Adds a term or a replacement. Type a replacement as `heard = correct`, for example `nim bus = Nimbus`. |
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
