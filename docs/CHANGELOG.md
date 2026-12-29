# Change log

## 0.2.0

- Press `a` on the start screen to ask a question about your past notes. Smol answers from the notes in your profile folders with a local Ollama model and shows the sources. `Enter` opens a source in Obsidian. Run `ollama pull embeddinggemma` first.
- After the summary, Ollama suggests tags and a title for the note. The tags go into the frontmatter. If you typed no title, the app shows the suggested title for you to edit before it writes the note. Set `llm.title_and_tags` to `false` to turn this off.
- The included summary prompt writes each action item as an Obsidian task that you can tick.
- Download "Speaker voices" on the Models screen (about 33 MB). Then processing splits the call audio into voices, and the review screen shows the voice of each call line and a suggested name, for example `A · Priya?`. Press `v` to label all the lines of a voice.
- Each speaker and each voice has its own colour on the recording and review screens.
- Settings > Transcription > Voices turns the voice split on or off (`asr.voices`).
- The wrap-up screen has a Voices row to skip the voice split for one session. smolscribe skips it when your speaker marks name only one person.
- The Models screen offers `nemotron-3.5-streaming`, the NVIDIA Nemotron 3.5 ASR Streaming model, on the Mac and on Linux. It is a 0.8 GB download and finds the language itself. The live text reads each part of the audio one time, so words show sooner and are final at once.
- The Models screen lists the models of every speech library on your computer. When you pick a model, smolscribe also saves its library to `asr.backend`.
- Press `d` on the Models screen to delete a model that you do not use. The top bar shows the disk space that the models use.
- After you edit a line on the review screen, smolscribe shows the changed words as replacements for the dictionary. Press `Enter` to add them. smolscribe also fixes the same words in the other lines of the session.
- `u` on the review screen also undoes the last label.
- The review screen shows `d Delete` at the bottom. It shows `u Undo` after you delete a line, a note or a bookmark.
- The start screen shows **People**: the people in your sessions of the last 30 days, with how many sessions and how long each one spoke.
- Press `t` in the sessions list to delete the transcript files of a session. The note in your vault stays. Set `general.transcript_retention_days` to delete them automatically some days after the note is written.
- `smolscribe --vault FOLDER` uses a different vault for one run. The config file does not change. The environment variable `SMOLSCRIBE_VAULT` does the same. The Obsidian plugin uses it to open smolscribe on the vault that Obsidian has open.
- Add your own theme: put a TOML file in `~/.config/smolscribe/themes/`, then select it in Settings. A file can set each colour, or change some colours of a built-in theme.
- Smol can find items in your sessions and wear them. Pick one in Settings > Mascot > Item (`mascot.item`).
- Smol has a few surprises on the start screen. Settings > Mascot > Animation turns them off.
- The processing screen tells you what each step does, with a line under the bars.
- The footer and help screens mark each key that needs Shift with `⇧`, for example `⇧?` for help and `⇧L` to label many lines.
- The docs have a Credits page. It names the NVIDIA Parakeet speech models, the voice models and the libraries that run them, with their licences.
- A shortcut pressed directly after typing no longer loses the last letters. This was a problem with `Ctrl+S` on the wrap-up and prompt screens, and with `Enter` in Ask your notes.
- A wrong `ui.theme` no longer stops smolscribe. It starts with the default theme and shows the error.
- On Linux, the warning for a silent call tells you to check the default output. It gave the macOS permission steps before.
- Closing a screen while it works no longer stops smolscribe with an error. This was a problem on Ask your notes, Doctor, Models and the prompt screen.

## 0.1.0

- Run `smolscribe` to record a meeting or a voice note and see the text live.
- A meeting starts after two consent questions and a ready screen.
- During a recording, `n` adds a note, `b` adds a bookmark, `s` adds a speaker mark, `p` pauses, `m` mutes your microphone and `space` stops.
- Press `Tab` in the speaker input to complete a name that you used before.
- The wrap-up screen asks for the profile, the title, the vault folder and the summary, then writes the note.
- On the review screen, you can label speakers, edit text, add, move or delete notes, undo a delete, and transcribe again.
- The start screen shows your recent sessions and your recording time for the last 7 days.
- In the sessions list (`l`), you can process or review a session, or delete its audio.
- smolscribe deletes the audio of a transcribed session on its `delete_after` date, and never deletes audio that has no transcript.
- `smolscribe record` and `smolscribe record --mic-only` record a session from the command line.
- `smolscribe process` transcribes each channel of a session and writes the note.
- `smolscribe summarise` writes a summary of a session with a local Ollama model.
- smolscribe writes each note from a Jinja template, with your notes and bookmarks as Obsidian block links.
- smolscribe never replaces a file in your vault.
- A profile with `write = "append"` adds each session to the end of one note.
- A note folder can use placeholders, for example `Meetings/{{ date }}/{{ slug }}`.
- The dictionary replaces words in the transcript.
- When smolscribe saves `~/.config/smolscribe/config.toml`, it keeps your comments and the last 5 backups.
- The Settings screen (`c`) edits the config, the dictionary, the summary prompt, the templates, the microphone and the mascot.
- You can keep your templates in any folder, for example in your vault.
- Pick one of 7 colour themes in Settings or with `ui.theme`.
- smolscribe warns you when a meeting starts through speakers.
- `smolscribe doctor` and the Doctor screen check the microphone, permissions, disk, speech model and Ollama, and show a fix for each problem.
- The Models screen downloads a speech model and shows a progress bar.
- You can change the shape, colour and size of Smol, the mascot.
- `install.sh` installs smolscribe with uv, and `smolscribe upgrade` upgrades it.
- Linux x86_64 support is in alpha.
- The docs are at docs.smolscribe.dev.
