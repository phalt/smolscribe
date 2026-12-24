# Settings in the app

Press `c` on the start screen to open the settings. There you can change your config, dictionary, templates and summary prompt.

![The Settings screen](screens/50-settings.svg)

Select a section on the left, then a value on the right. The grey line at the bottom tells you what the selected value does. This page describes only the parts that need more information. The [config reference](config-reference.md) describes each value.

| Key | What it does |
| --- | --- |
| `↑` `↓` | Move between sections or values. |
| `Enter` or `→` | Open a section, or change a value. |
| `←` | Go back to the sections. |
| `ctrl+s` | Save. |
| `Esc` | Go back to the start screen. If you have changes that you did not save, smolscribe asks first. |

**smolscribe does not save your changes until you press `ctrl+s`.** Until then, the top bar shows **Unsaved**. The next recording uses the new settings. You do not have to start smolscribe again.

When you type a path, press `Tab` to complete the name of a folder. If a value is not correct, smolscribe shows the error and does not save.

## Microphone

Go to Capture > **Mic** to select a microphone. **Default** is the input device in the sound settings of your computer.

![The microphone list](screens/59-settings-mic.svg)

smolscribe reads the list when it starts. If you connect a microphone after that, start smolscribe again.

## Live text

![The Transcription section](screens/51-settings-live.svg)

Two settings under Transcription control [live text](recording.md#live-text):

- **Chunk** is the number of seconds between updates. A lower value shows the text sooner, but uses more of the GPU or CPU.
- **Window** is the number of seconds of audio that each update uses. It must be at least 3 times **Chunk**.

## Summary

**Model** shows the list of models from Ollama. When you select a model, the summary also turns on. If Ollama does not run, you can type the name of a model. **Ask model** is the embedding model for [Ask your notes](ask.md).

![The Ollama model list](screens/52-settings-ollama.svg)

## Profiles

Press `a` to add a [profile](config.md#profiles), or `x` to delete the selected profile. You must have one profile or more.

![The Profiles section](screens/53-settings-profiles.svg)

## Templates

**Folder** is your [templates folder](templates.md#where-templates-live). **Seed** copies the built-in templates into that folder, and changes your profiles to use the copies. It never replaces a file.

Select **Templates** to see each template with a sample session. If a template has an error, the screen shows the error and its line.

![The Templates screen](screens/71-templates.svg)

| Key | What it does |
| --- | --- |
| `a` | Show two sessions in one note, for a profile with `write = "append"`. |
| `w` | Write the preview to a new note in your vault. |
| `s` | Copy the built-in templates into a folder and use that folder. smolscribe saves this change immediately. |
| `Esc` | Go back. |

## Dictionary

![The Dictionary screen](screens/54-dictionary.svg)

The [dictionary](notes.md#dictionary) corrects names. Type a sentence in **Test** to see it after the replacements.

| Key | What it does |
| --- | --- |
| `Tab` | Move between Terms, Replacements and Test. |
| `Enter` | Change the selected entry. |
| `a` | Add an entry. Type a replacement as `heard = correct`, for example `nim bus = Nimbus`. |
| `x` | Delete the selected entry. |
| `ctrl+s` | Save. |
| `Esc` | Go back to the settings. This does not save your changes. |

## Prompt

![The Prompt screen](screens/56-prompt.svg)

The left side shows the prompt for [summaries](summary.md). The right side shows the text that smolscribe sends with the prompt, from your newest transcribed session. Press `Tab` to move between the two sides, and `ctrl+s` to save. smolscribe first copies the old prompt to a backup file.

## Mascot

![The Mascot section with the cat in peach](screens/84-settings-mascot-cat.svg)

Smol can be a blob, a cat or an octopus. There are 9 colours and two sizes. To stop the movement, turn off **Animation**.

During a recording, Smol is only a small face in the bottom bar. To show all of Smol, set **Recording screen** to Full.

### Items

Smol can find an item to wear when smolscribe writes your note. This occurs in about 1 session in 4.

![The written screen after Smol finds a wizard hat](screens/114-written-find.svg)

There are 10 items, and some are rare. To wear an item, select it in **Item**. The list shows `???` for each item that Smol did not find yet.

![The list of items](screens/113-settings-mascot-items.svg)
