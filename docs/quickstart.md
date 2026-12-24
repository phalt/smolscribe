# Quick start

Follow these steps to record a short meeting and write a note to your vault. First, [install](install.md) smolscribe and download a speech model.

## 1. Set your name and vault

Run `smolscribe`, then press `c` to open the settings.

![The start screen](screens/01-start.svg)

In **General**, set **Name** and **Vault**. Press `ctrl+s` to save. Then press `Esc` to go back.

![The Settings screen](screens/50-settings.svg)

## 2. Start a meeting

Press `m`. smolscribe asks two questions about consent. Press `y` for each question. Then press `Enter` to start the recording.

To record only yourself, press `v` for a voice note. A voice note has no consent questions.

## 3. Take notes

| Key | What it does |
| --- | --- |
| `n` | Add a note. |
| `b` | Add a bookmark. |
| `s` | Name the person who speaks on the call. |
| `p` | Pause. smolscribe records nothing until you press `p` again. |
| `shift+?` | Show all the keys. |

![The recording screen](screens/05-meeting.svg)

## 4. Stop and wrap up

Press `space`, then press `y`. The wrap-up screen opens. Type a title, and select a profile and a folder. Then press `ctrl+s`.

![The wrap-up screen](screens/18-wizard.svg)

## 5. Review and write

When the transcript is ready, the review screen opens. Press `l` to name the speaker of a line. Press `w` to write the note.

![The review screen](screens/29-review.svg)

The last screen shows the path of the note.

![The note is written](screens/24-written.svg)

## Next steps

- [Correct the names that the model gets wrong](notes.md#dictionary)
- [Add a summary with Ollama](summary.md)
- [Add a profile for each type of meeting](config.md#profiles)
- [Change the layout of the note](templates.md)
