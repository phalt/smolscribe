# Record a session

`smolscribe record` records your microphone and the system audio into a new session folder. It runs in the terminal and has no screens. The TUI comes in a later version.

## Before you record

smolscribe v1 runs only on an Apple Silicon Mac with macOS 14.2 or later.

Your terminal app needs two permissions. Set them in System Settings, Privacy & Security:

- **Microphone**. macOS asks for this permission the first time you record.
- **Screen & System Audio Recording**, under **System Audio Recording Only**. macOS does not always ask for this permission. Add your terminal app by hand, then quit the terminal and open it again.

If the second permission is missing, macOS gives silence and no error. If the system audio has no sound for 10 seconds, smolscribe tells you, and it tells you again when you stop. This is correct when no call or video plays, for example when only you talk.

## Start and stop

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

A speaker mark always applies to the call audio (`system`). The microphone is you.

## Voice notes

To record only yourself, for example a voice note, use `--mic-only`:

```sh
smolscribe record --mic-only
```

smolscribe asks no consent questions, records only `mic.wav`, and does not check the system audio. `meta.toml` has no `[consent]` table.

## Pause

A pause is off the record. While you pause, smolscribe writes silence to both WAV files and does not keep the audio. The session clock continues, so the times in the WAV files and in `events.jsonl` agree with the wall clock. `events.jsonl` gets a `pause` event with `action` `start`, and one with `action` `end`.

## Audio files

smolscribe writes `mic.wav` and `system.wav` at the rate that each source gives, as mono 16-bit audio. AirPods give 24 kHz. The built-in microphone and the system audio give 48 kHz. The process stage changes the rate to 16 kHz.

The microphone hears sound about 77 ms after the system audio, because the speakers and the microphone add a delay. This delay does not move a note to a different place, so smolscribe does not correct it.

## If smolscribe stops without Ctrl-C

smolscribe writes the WAV sizes to disk each second, and writes each note to disk when you press Enter. If smolscribe stops without Ctrl-C, for example after a crash or `kill -9`, you keep the audio up to the last second and all the notes.

`meta.toml` then has no `ended_at`, so smolscribe knows that the session is unfinished. See [Session files](session-files.md).

## If a source does not start

- If the system audio does not start, smolscribe records the microphone only. `meta.toml` gets `system_missing = true`.
- If the microphone does not start, smolscribe stops and shows the error.
