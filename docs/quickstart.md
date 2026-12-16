# Quick start

This page records a short meeting and writes its note into your vault. First, [install](install.md) smolscribe and download the speech model. Linux does not record yet. See [Linux](linux.md).

## 1. Set your name and your vault

Start smolscribe:

```sh
smolscribe
```

![The start screen](screens/01-start.svg)

Press `c` to open the settings. In **General**, set **Name** and **Vault**. Press `^s` to save. Then press `Esc` to go back to the start screen. See [Settings in the app](settings.md).

![The Settings screen](screens/50-settings.svg)

## 2. Start a meeting

Press `m` for a meeting. Answer the two consent questions with `y`. If you answer `n`, smolscribe records nothing. Then press `Enter` on the ready screen to start the recording.

For a voice note, press `v`. A voice note records only your microphone and asks no questions.

## 3. Add notes while you record

| Key | What it does |
| --- | --- |
| `n` | Adds a note at the session time. |
| `b` | Adds a bookmark. |
| `s` | Sets the name of the speaker on the call audio. |
| `p` | Pauses. A pause is off the record. |
| `?` | Shows all the keys. |

![The recording screen](screens/05-meeting.svg)

## 4. Stop

Press `space`, then `y`.

## 5. Wrap up

The wrap-up screen opens. Type a title, and pick the profile and the vault folder. Press `ctrl+s`.

![The wrap-up screen](screens/18-wizard.svg)

## 6. Review and write

smolscribe transcribes the audio, then the review screen opens. Press `l` to label the speaker of a line. Press `w` to write the note into your vault.

![The review screen](screens/29-review.svg)

The screen shows the path of the note. Press `Enter` to return to the start screen.

![The note is written](screens/24-written.svg)

## Next steps

- [Record a session](recording.md) tells you about live text, pauses and the `smolscribe record` command.
- [Review a transcript](review.md) tells you how to label speakers, correct text and move notes.
- [Notes](notes.md) tells you about the dictionary, the note format and the wrap-up screen.
- [Summarise a session](summary.md) adds an Ollama summary to each note.
- [Configuration](config.md#profiles) adds your own profiles and templates.
