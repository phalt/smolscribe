# Process a session

The app makes the transcript and the note after the [wrap-up screen](notes.md#wrap-up-in-the-app). You can also do this with a command.

First, download a [speech model](doctor.md#download-a-model). Then run:

```sh
smolscribe process 2026-12-13_140005
```

Give the session id, or the path of a session folder. smolscribe writes `transcript.jsonl` and `note.md` in the session folder. It does not write to your vault. To write the note to your vault, open the session in the [sessions list](sessions.md).

On a Mac with Apple silicon, one hour of audio takes about 1 to 4 minutes for each channel. A meeting has two channels.

## The steps

1. smolscribe transcribes the microphone and the call separately, so it does not mix your words with the words of other people.
2. It corrects names with your [dictionary](notes.md#dictionary), and keeps the original text.
3. If the [speaker voices model](doctor.md#speaker-voices) is on your computer, it splits the call into voices.
4. It puts your notes, bookmarks and pauses into the transcript at their times.
5. If [summaries](summary.md) are on, Ollama writes a summary.
6. smolscribe writes the note from your [template](templates.md).

A meeting uses the `meeting` profile, and a voice note uses the `voice_note` profile. If you selected a different profile on the wrap-up screen, smolscribe uses that profile.

## Options

For one run, you can change your name, add dictionary replacements, or turn the summary on or off. See the [command reference](cli.md#smolscribe-process-session).

## Run it again

While you have the audio, you can process a session again at any time. For example, do this after you change the dictionary or the model.

A new run makes a new transcript, so it does not keep your labels and edits from review. If there are labels or edits, smolscribe copies the old transcript to `transcript.prev.jsonl` and tells you.

A new run uses the same voice split again. To split the call again, first delete `voices.jsonl` from the session folder.

You can also process an unfinished session, for example after a crash.
