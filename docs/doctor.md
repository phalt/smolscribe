# Doctor and models

`smolscribe doctor` checks that your computer can record and process a session. The app shows the same checks on the Doctor screen. The Models screen downloads and deletes speech models and the speaker voices model.

## Run the checks

```sh
smolscribe doctor
```

Each line shows a status, the check, and the result. A line with a problem also shows the fix.

| Status | Meaning |
|---|---|
| `✓` | The check passed. |
| `!` | A warning. You can record, but something can go wrong. |
| `✗` | A failure. Fix it before you record or process. |
| `·` | Information. smolscribe did not check this item. |

`smolscribe doctor` exits with code 1 when a check fails. Warnings do not change the exit code.

![The Doctor screen](screens/13-doctor.svg)

In the app, press `d` on the start screen. Press `r` to check again, `m` to open the Models screen, and `Esc` to go back.

## The checks

| Check | Fails or warns when | Fix |
|---|---|---|
| Platform | The computer is not a Mac with Apple silicon or a Linux x86_64 computer. | Use a Mac with Apple silicon, or see [Linux](linux.md). |
| macOS | The version is earlier than 14.2. System audio capture needs 14.2. | Update macOS. |
| Microphone | The microphone does not start, or one second of recording is all zeros. macOS sends zeros when the terminal does not have the Microphone permission. The check records the microphone in `capture.mic_device`. If that microphone is not connected, the check warns. | Open System Settings > Privacy & Security > Microphone and turn on your terminal app. For a microphone that is not connected, connect it, or pick another one in Settings, Capture, Mic. |
| Output | The macOS output device is speakers. | Use headphones. |
| System audio | The terminal app does not have the System Audio Recording permission. smolscribe reads the permission with a private macOS call. If the call does not work, the check shows "Not checked". If macOS did not ask for the permission yet, the check shows "Not asked yet". | Open System Settings > Privacy & Security > Screen & System Audio Recording and turn on your terminal app. If the call audio is silent during a recording, the recording screen warns you. |
| Disk | Less than 1 GB is free for the sessions folder. One hour of a meeting uses about 700 MB. | Free some disk space. |
| ASR model | The model in `asr.model` is not in the Hugging Face cache. | Download the model on the Models screen, or run the command that `smolscribe doctor` shows. |
| Ollama | The summary is on (`llm.enabled`), and Ollama does not run or does not have the model. The summary is optional, so this is a warning. | Run `ollama serve`, or `ollama pull` the model. |
| Ask | `llm.model` has a model, but Ollama does not run or does not have the embedding model for [Ask your notes](ask.md). Ask is optional, so this is a warning. | Run `ollama serve`, or `ollama pull embeddinggemma`. |

The microphone check records one second of audio. smolscribe does not keep this audio.

Linux has different checks for the audio. See [Doctor on Linux](linux.md#doctor-on-linux).

## Download a model

In the app, press `s` on the start screen, or `m` on the Doctor screen. The Models screen shows each model with its languages and its size. `◆` marks the model in your config. `✓` marks a model that is on your computer. The top bar shows the disk space that the models on your computer use.

| Model | Languages | Size |
|---|---|---|
| `parakeet-tdt-0.6b-v3` | 25 European languages | 2.5 GB |
| `parakeet-tdt-0.6b-v2` | English | 2.5 GB |
| `parakeet-tdt-1.1b` | English | 4.3 GB |
| `parakeet-tdt_ctc-110m` | English | 0.5 GB |
| `nemotron-3.5-streaming` | 32 languages | 0.8 GB |

![The Models screen](screens/15-models.svg)

The default model is `parakeet-tdt-0.6b-v3`. smolscribe was tested with this model. On Linux, the Models screen shows two models: `parakeet-tdt-0.6b-v3-onnx` and `nemotron-3.5-streaming`. See [Speech model](linux.md#speech-model).

### Nemotron streaming

`nemotron-3.5-streaming` is the NVIDIA Nemotron 3.5 ASR Streaming model. It reads each part of the audio one time, so each word of the live text is final when it shows. It runs on the CPU, on the Mac and on Linux. On Linux, it uses less CPU and memory than Parakeet. The download is small because the weights are 4-bit. 4-bit weights can make more errors than the full model. See [Nemotron](processing.md#nemotron).

1. Select a model with the arrow keys.
2. Press `Enter`. If the model is not on your computer, the download starts and a progress bar shows the bytes.
3. When the download is complete, smolscribe writes the model to `asr.model` and its library to `asr.backend` in the [config](config.md). The old config goes to a backup file.

To stop a download, press `Esc`. smolscribe deletes the part of the file that it downloaded. The next download starts from zero.

When the download ends, the screen shows `✓ Downloaded` or `Cancelled` and the model name.

A model goes into the Hugging Face cache, `~/.cache/huggingface/hub/`. smolscribe downloads only `config.json` and `model.safetensors`.

## Speaker voices

The last row, "Speaker voices", is not a speech model. It splits the call audio into voices after the transcript. The review screen then shows a voice for each call line, and you can label a voice with one key. See [Voices](review.md#voices). It works on a Mac and on Linux, and it is optional. To stop the voice split and keep the model, set Settings > Transcription > Voices to off.

Press `Enter` on the row to download it, and `d` to delete it. It does not change `asr.model`. The download is about 33 MB:

- `model.onnx` from `csukuangfj/sherpa-onnx-pyannote-segmentation-3-0`: pyannote segmentation 3.0, which finds the speech.
- `wespeaker_en_voxceleb_resnet34_LM.onnx` from `csukuangfj/speaker-embedding-models`: a WeSpeaker model, which tells the voices apart.

The voice split runs on the CPU with sherpa-onnx. In tests on 4 CPU cores, it needed about 0.1 seconds for each second of call audio. So a call of one hour adds about 6 minutes to processing.

## Delete a model

You need only the model in your config. To get disk space back, delete the other models:

1. Select a model that has `✓` with the arrow keys.
2. Press `d`.
3. Press `y` to delete the model, or `n` to keep it.

![Delete a model](screens/90-models-delete.svg)

smolscribe deletes the model folder from the Hugging Face cache and shows the disk space that it got back. You cannot delete the model in your config. To delete it, use a different model first.

![The model is deleted](screens/91-models-deleted.svg)

Other apps can use the same Hugging Face cache. If an app uses a model that you delete, that app must download it again. To get a deleted model again, press `Enter` on it.

## Privacy

smolscribe connects to Hugging Face only when you start a download. The Models screen does not connect to Hugging Face when it opens. The sizes in the list are part of smolscribe.

During a session, smolscribe sets `HF_HUB_OFFLINE=1`, so recording and processing do not connect to Hugging Face. The download runs in a separate process that turns offline mode off for that process only.
