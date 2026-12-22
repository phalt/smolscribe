# Process a session

`smolscribe process` changes the audio of a session into a transcript and a note. It runs on your computer and sends nothing to the internet.

## Before you process

On a Mac, smolscribe runs the NVIDIA Parakeet speech model `mlx-community/parakeet-tdt-0.6b-v3` with parakeet-mlx. For Linux, see [Linux](#linux). The model is about 2.5 GB. It has the CC BY 4.0 licence. See [Credits](credits.md). smolscribe does not download it during processing. Download it one time:

```sh
uvx --from huggingface-hub hf download mlx-community/parakeet-tdt-0.6b-v3 config.json model.safetensors
```

You can also download it on the Models screen in the app (see [Doctor and models](doctor.md)). The model goes to the Hugging Face cache, `~/.cache/huggingface/hub/`. If the model is not there, `smolscribe process` stops and shows this command. To use a different model, set `asr.model` in the [config](config.md).

smolscribe sets `HF_HUB_OFFLINE=1` before it loads the model, so it does not connect to Hugging Face while it records or processes. If you set `HF_HUB_OFFLINE` in your shell, smolscribe uses your value. The download command above connects to Hugging Face, so it can show a warning about unauthenticated requests. You can ignore this warning. A Hugging Face token only gives higher download limits.

## Run it

Give the session folder, or the session id:

```sh
smolscribe process 2026-12-13_140005
```

smolscribe then does these steps:

1. It reads `mic.wav` and `system.wav` and changes each one to 16 kHz.
2. It transcribes each WAV file on its own. A voice note has no `system.wav`, so smolscribe transcribes only the microphone. Where a WAV file has 1 second or more of digital silence, smolscribe transcribes the parts on each side of it on their own. The call audio has digital silence when nobody talks, and a pause writes it too. Without this cut, the model can stop early and lose a whole turn.
3. It adds the start offset of each WAV file from `meta.toml`, so each utterance has a session time.
4. It applies the dictionary to each utterance and keeps the original text in `raw`.
5. It writes `transcript.jsonl`, and it adds the `[asr]` table to `meta.toml`.
6. If the [speaker voices model](doctor.md#speaker-voices) is on your computer, it splits `system.wav` into voices. It writes `voices.jsonl` and gives each call line in `transcript.jsonl` a voice. It prints the number of voices. See [Voices](review.md#voices).
7. It puts your notes, bookmarks and pauses into the transcript, and writes `note.md` in the session folder.

In the P2 tests on an Apple Silicon Mac, the model needed 0.01 to 0.07 seconds for each second of audio. So one hour of audio on one channel takes about 1 to 4 minutes.

## Options

smolscribe reads your name, the dictionary, the model and the sessions folder from the [config](config.md). These options change them for one run:

- `--user-name` sets your name for the microphone channel. The default is `general.user_name`. The call audio is `Them` until you add a speaker mark with `/s`.
- `--replace` adds a dictionary replacement to the replacements in the config, for example `--replace "nim bus=Nimbus"`. Use it again for each replacement. A replacement matches whole words and ignores case. See [Notes](notes.md).
- `--sessions` sets the folder that holds the session folders, if you use a session id. The default is `general.sessions_dir`.
- `--summary` and `--no-summary` turn the Ollama summary on or off. The default comes from `llm.enabled` and the profile. See [Summarise a session](summary.md).

The note uses the template of a profile. A session with consent uses the `meeting` profile. A voice note uses the `voice_note` profile. See [Profiles](config.md#profiles).

## Run it again

You can process a session again at any time. smolscribe transcribes the audio again and replaces `transcript.jsonl` and `note.md`. If the session has `voices.jsonl`, smolscribe gives the new lines their voices from it, and does not split the audio again. To split the audio again, delete `voices.jsonl` first. The same audio and the same model give the same `transcript.jsonl`. A new run cannot keep speaker labels or text edits, because the utterances are new. If `transcript.jsonl` has labels or edits, smolscribe copies it to `transcript.prev.jsonl` before it writes the new file, and tells you.

The note in the session folder is not the note in your vault. smolscribe never replaces a note in your vault.

## Unfinished sessions

If the recording stopped without Ctrl-C, `meta.toml` has no `ended_at`. smolscribe processes the audio up to the last second that was saved. It reads the session duration from the WAV files.

## Long recordings

smolscribe cuts the audio into parts of 120 seconds that overlap by 15 seconds. Where two parts overlap, smolscribe keeps one copy of each word. The parakeet-mlx command line uses the same method.

## Nemotron

The `onnx-nemotron` backend runs `onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4` with ONNX Runtime on the CPU, on the Mac and on Linux. To use it, press `Enter` on `nemotron-3.5-streaming` on the Models screen. The download is about 0.8 GB:

```sh
uvx --from huggingface-hub hf download onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4 encoder.onnx encoder.onnx.data decoder.onnx decoder.onnx.data joint.onnx joint.onnx.data vocab.txt
```

The model reads the audio in parts of 560 ms, one time each. It does not cut long recordings into parts of 120 seconds. The model finds the language. A sentence ends at a full stop or at a pause of 1.5 seconds or more.

On the 4-core cloud computer, the model used about 0.25 seconds of CPU time for each second of audio and channel, and about 1 GB of memory. The speed on a Mac is not measured yet.

## Linux

On Linux, smolscribe uses the same Parakeet model through onnx-asr and ONNX Runtime on the CPU. The backend is `onnx-parakeet` and the model is `istupakov/parakeet-tdt-0.6b-v3-onnx`, with full-precision weights. The download is about 2.5 GB:

```sh
uvx --from huggingface-hub hf download istupakov/parakeet-tdt-0.6b-v3-onnx config.json encoder-model.onnx encoder-model.onnx.data decoder_joint-model.onnx vocab.txt
```

smolscribe does not use the int8 weights. With them, the model left out whole sentences.

ONNX Runtime uses all the CPU cores but one. The free core records the audio and runs the app. See [CPU and memory](linux.md#cpu-and-memory).

## Silence

A pause writes silence to the WAV files. The speech model writes no text for silence, so a pause adds no utterances. If you record a meeting with no call audio, `system.wav` holds only silence and gives no utterances.
