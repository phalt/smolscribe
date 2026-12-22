# Record a session

smolscribe records your microphone and the system audio into a new session folder. You can record in the app, or with the `smolscribe record` command.

## Before you record

smolscribe runs on an Apple Silicon Mac with macOS 14.2 or later, and on Linux x86_64. Linux support is alpha. See [Linux](linux.md#how-smolscribe-records).

Linux has no permission steps. On a Mac, your terminal app needs two permissions. Set them in System Settings, Privacy & Security:

- **Microphone**. macOS asks for this permission the first time you record.
- **Screen & System Audio Recording**, under **System Audio Recording Only**. macOS does not always ask for this permission. Add your terminal app by hand, then quit the terminal and open it again.

Use headphones for a meeting. With speakers, the microphone hears the call, and the transcript has the call twice. When a meeting starts and the output device is speakers, smolscribe shows a warning. To turn off the warning, set **Speaker warning** to Off in Settings, Capture.

![The speaker warning](screens/12-meeting-speakers.svg)

To record a microphone that is not the default input device, set **Mic** in Settings, Capture. See [Settings in the app](settings.md#microphone).

If the second permission is missing, macOS gives silence and no error. If the system audio has no sound for the first 10 seconds, smolscribe tells you. `smolscribe record` also tells you when you stop. No sound is correct when no call or video plays, for example when only you talk.

## Record in the app

```sh
smolscribe
```

The start screen asks what you want to record:

- Press `m` for a meeting. smolscribe records your microphone and the call audio. First it asks the two consent questions. Press `y` or `n` for each question. If you press `n`, smolscribe records nothing. After two `y` answers, the ready screen shows. Press `Enter` to start the recording, or `Esc` to go back.

![The ready screen](screens/80-ready.svg)

- Press `v` for a voice note. smolscribe records only your microphone and asks no questions.

![The start screen with six months of sessions](screens/86-start-history.svg)

The start screen also shows your sessions. smolscribe reads these values from the session folders each time the start screen opens:

| Item | What it shows |
|---|---|
| **Week** | The recorded time in the last 7 days. The line below it shows the change from the 7 days before. |
| **Sessions** | The number of sessions that have audio or a transcript. |
| **Words** | The number of words in all your transcripts. |
| **Recorded time, last 7 days** | One bar for each day. The last bar is today. |
| **People, last 30 days** | The people in your sessions of the last 30 days, most sessions first. The bar and the time at the right show how long each person spoke. The number is the sessions. smolscribe uses the speaker labels from review and the speaker marks. Lines with no name, your own name (`general.user_name`) and the names "All", "Them" and "Everyone" do not count. |
| **Recent** | Your newest sessions, with the start time and the length. `◆` is a meeting and `◇` is a voice note. |
| **Notes per day** | One square for each day. Each column is a week, from Monday to Sunday. A brighter square shows more transcribed sessions on that day. |

The terminal size changes what the start screen shows. A terminal with fewer than 30 rows does not show **Notes per day**. In a narrow terminal, **People** shows only the names and the number of sessions. A terminal with fewer than 80 columns does not show **People**. A terminal with 40 rows or more shows more recent sessions, more people, taller bars and the number of notes today. The grid shows as many weeks as the width allows, up to one year.

![The recording screen](screens/05-meeting.svg)

The recording screen shows the session time at the top right. The live text fills the screen. When the live text is long, it scrolls, and two empty lines stay under the last line. At the bottom, the meters show the sound level of the microphone (`mic`) and of the call audio (`call`).

![A long recording, with two empty lines under the last line](screens/61-meeting-long.svg)

Smol, the smolscribe mascot, is the small face at the start of the bottom bar. Smol blinks, listens while someone speaks, and sleeps while you pause. The recording screen shows only this small face, so Smol does not take your attention during a meeting. To show the full Smol in the corner, or to change its shape or colour, see [Mascot settings](settings.md#mascot).

On the processing and written screens, a larger Smol sits in the bottom-right corner. On the start screen, Smol sits below the record choices, and waits and blinks. At some times of the day, Smol does something else on the start screen. After you stop, Smol writes while smolscribe transcribes, thinks while it makes the summary, and cheers when the note is in your vault. Smol has the same colour in every theme. The default colour is Mauve. Smol can also find [items](settings.md#items) to wear.

![The recording screen during a pause](screens/07-paused.svg)

| Key | What it does |
| --- | --- |
| `n` | Opens a note input. Enter saves the note with the session time. Esc cancels. |
| `b` | Opens a bookmark input. Type a short label and press Enter. |
| `s` | Opens a name input. The name is the speaker on the call audio from this time on. Type the start of a name that you used before, and press Tab to complete it. |
| `m` | Mutes or unmutes your microphone. The call audio continues. See [Mute the microphone](#mute-the-microphone). |
| `p` | Pauses or resumes. See [Pause](#pause). |
| `space` | Stops the recording. smolscribe asks first. Press `y` to stop or `n` to continue. |
| `ctrl+q` | Asks the same stop question during a recording. On the start screen, it quits. |
| `shift+?` | Shows the keys. |

While an input is open, all keys go to the input.

smolscribe writes each note, bookmark, speaker mark, mute and pause to `events.jsonl` when you press the key. Then the screen shows it.

After you stop, the wrap-up screen opens. There you pick the profile, the title and the vault folder, and smolscribe makes the note. See [Wrap up in the app](notes.md#wrap-up-in-the-app).

### Live text

The live text is a preview. After you stop, smolscribe makes the full transcript, and the note uses only that transcript.

Every 2 seconds, smolscribe transcribes the last 12 seconds of each channel again. A word becomes final when two passes in a row agree on it. A final line shows about 3 to 5 seconds after the speech. When a person talks for a long time with no pause, a line can show more than 10 seconds after the speech. The dim line at the end shows the words that are not final yet. Your notes, bookmarks and speaker marks show in the live text at their session times.

If a channel is silent for one chunk, smolscribe does not transcribe that chunk. This keeps the GPU or the CPU free when nobody speaks.

smolscribe appends each final line to `live.jsonl` in the session folder. After a crash, the lines up to the crash stay in the file. No step reads `live.jsonl`.

To change the delay, set `live.chunk_s` and `live.window_s` in the [config](config.md).

With the [Nemotron model](processing.md#nemotron), smolscribe reads each part of the audio one time. Each word is final when it shows. The dim line holds the words of a line that is not complete yet. `live.window_s` does nothing for this model.

smolscribe loads the speech model when the recording starts. This takes a few seconds. smolscribe keeps the audio during this time, so the live text starts with the first words.

Live text needs the speech model on your computer. If the model is not there, the start screen and the recording screen tell you. smolscribe still records, and your notes still work. The [Process a session](processing.md) page tells you how to get the model.

## Record with a command

```sh
smolscribe record
```

smolscribe asks two consent questions. If you answer no to a question, smolscribe records nothing. Then smolscribe shows the session folder and starts to record.

- To add a note, type the note and press Enter. smolscribe saves the note with the session time.
- To add a bookmark, type `/b` and a short label, for example `/b Decision on pricing`, and press Enter.
- To say who speaks on the call audio from now on, type `/s` and a name, for example `/s Sam`, and press Enter.
- To pause, type `/p` and press Enter. Type `/p` again to resume.
- To stop, press Ctrl-C.

smolscribe saves the session in `general.sessions_dir` from the [config](config.md). The default folder is `~/.local/share/smolscribe/sessions/`. Use `--sessions` to save one session in a different folder.

Each note, bookmark and speaker mark goes to `events.jsonl` with the time when you pressed Enter:

```json
{"t": 14.32, "type": "note", "text": "Check quarterly targets"}
{"t": 52.1, "type": "bookmark", "label": "Decision on pricing"}
{"t": 96.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}
```

A speaker mark always applies to the call audio (`system`). The microphone is you. Each name gets its own colour in the live text, and the call lines after a mark use the colour of that name.

## Voice notes

To record only yourself, for example a voice note, use `--mic-only`:

```sh
smolscribe record --mic-only
```

smolscribe asks no consent questions, records only `mic.wav`, and does not check the system audio. `meta.toml` has no `[consent]` table.

## Pause

A pause is off the record. While you pause, smolscribe writes silence to both WAV files and does not keep the audio. The session clock continues, so the times in the WAV files and in `events.jsonl` agree with the wall clock. `events.jsonl` gets a `pause` event with `action` `start`, and one with `action` `end`.

## Mute the microphone

Press `m` to mute your microphone. Use it when a person near you speaks and you do not want their voice in the note. smolscribe writes silence to `mic.wav`, and the call audio continues in `system.wav`. The top bar shows `MIC MUTED`. Press `m` again to unmute.

![The recording screen with the microphone muted](screens/79-meeting-muted.svg)

The session clock continues. `events.jsonl` gets a `mute` event with `action` `start`, and one with `action` `end`. The note does not show the mute. A pause does not change the mute: after you resume, the microphone stays muted until you press `m`.

`smolscribe record` has no mute command. Use `/p` to pause.

## Audio files

smolscribe writes `mic.wav` and `system.wav` at the rate that each source gives, as mono 16-bit audio. On a Mac, AirPods give 24 kHz, and the built-in microphone and the system audio give 48 kHz. On Linux, smolscribe uses the rate of each PulseAudio source. The process stage changes the rate to 16 kHz.

In tests on a Mac, the microphone audio was about 77 ms after the system audio. This delay does not move a note to a different place, so smolscribe does not correct it.

## If smolscribe stops without Ctrl-C

smolscribe writes the WAV sizes to disk each second, and writes each note to disk when you press Enter. If smolscribe stops without Ctrl-C, for example after a crash or `kill -9`, you keep the audio up to the last second and all the notes.

`meta.toml` then has no `ended_at`, so smolscribe knows that the session is unfinished. See [Session files](session-files.md).

## If a source does not start

- If the system audio does not start, smolscribe records the microphone only. `meta.toml` gets `system_missing = true`.
- If the microphone does not start, smolscribe stops and shows the error.
