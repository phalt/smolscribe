# Record a session

Press `m` on the start screen to record a meeting, or `v` for a voice note. A meeting records your microphone and the call. A voice note records only your microphone.

On a Mac, first give your terminal app [two permissions](install.md#mac-permissions).

**Use headphones for a meeting.** With speakers, your microphone records the call again, and the transcript has the call twice. If a meeting starts and the output device is speakers, smolscribe shows a warning. To turn off the warning, go to Settings > Capture > **Speaker warning**.

![The speaker warning](screens/12-meeting-speakers.svg)

## Start

Before a meeting, smolscribe asks two questions about [consent](privacy.md#consent). Press `y` for each question, then press `Enter` to start the recording. If you press `n`, smolscribe records nothing.

![The ready screen](screens/80-ready.svg)

A voice note has no consent questions.

## While you record

![The recording screen](screens/05-meeting.svg)

The screen shows the live text, with your notes and bookmarks at their times. The meters at the bottom show the sound level of your microphone (`mic`) and of the call (`call`). Use these keys:

| Key | What it does |
| --- | --- |
| `n` | Add a note. `Enter` saves it, `Esc` cancels. |
| `b` | Add a bookmark with a short label. |
| `s` | Name the person who speaks on the call from this time on. `Tab` completes a name that you used before. |
| `m` | [Mute](#mute-your-microphone) or unmute your microphone. |
| `p` | [Pause](#pause) or resume. |
| `space` | Stop. Press `y` to stop, or `n` to continue. |
| `ctrl+q` | Do the same as `space` during a recording. |
| `shift+?` | Show all the keys. |

If the call is silent for the first 10 seconds, smolscribe tells you. This is normal when nobody speaks. If people speak, check the System Audio Recording permission.

### Live text

The live text is a preview. When you stop, smolscribe transcribes the full recording again. Your note uses only that second transcript, which is more accurate.

A word is usually final 3 to 5 seconds after the speech. It can take longer when a person speaks for a long time with no pause. The dim words at the end can still change.

To change the speed of the live text, change **Chunk** and **Window** in [Settings](settings.md#live-text). With the [Nemotron model](doctor.md#nemotron), each word is final when it shows.

You can record and add notes without a speech model. Download a model later, then transcribe the session.

### Pause

During a pause, smolscribe keeps no audio until you press `p` again. The session clock continues, and the note shows the start and the end of the pause.

![The recording screen during a pause](screens/07-paused.svg)

### Mute your microphone

Press `m` when a person near you speaks and you do not want their voice in the note. The call audio continues, and the top bar shows `MIC MUTED`. Press `m` again to unmute. A pause does not change the mute.

![The recording screen with the microphone muted](screens/79-meeting-muted.svg)

## When you stop

The [wrap-up screen](notes.md#wrap-up-in-the-app) opens. There you select the title, the profile and the folder for the note.

## If there is a problem

If smolscribe crashes, you keep all your notes and the audio up to the last second. The [sessions list](sessions.md) shows the session as **Unfinished**, and you can process it.

If the call audio does not start, smolscribe records only your microphone. If the microphone does not start, smolscribe stops and shows the error.

## The start screen

![The start screen with six months of sessions](screens/86-start-history.svg)

The start screen shows your newest sessions, your recorded time and the people in your sessions. In **Recent**, `◆` is a meeting and `◇` is a voice note.

**People** shows the last 30 days. The number is the sessions with that person, and the bar is the time that the person spoke. smolscribe counts only people with a name. To give a name, label the speakers in [review](review.md), or press `s` while you record. Your own name is not in the list.

In **Notes per day**, each column is a week. A brighter square shows more sessions. A small terminal does not show **People** or **Notes per day**.

The small face is Smol, the smolscribe mascot. Smol listens, writes and sleeps while you work. You can [change how Smol looks](settings.md#mascot).

## Record with a command

```sh
smolscribe record
```

smolscribe asks the consent questions, then records until you press `ctrl+c`. For a voice note, use `smolscribe record --mic-only`.

During the recording, type a line and press `Enter`:

| You type | What it does |
| --- | --- |
| Any text | Adds a note. |
| `/b Decision on pricing` | Adds a bookmark. |
| `/s Sam` | Names the person who speaks on the call from this time on. |
| `/p` | Pauses. Type it again to resume. |

This command cannot mute the microphone. To make a note from the recording, use [`smolscribe process`](processing.md).
