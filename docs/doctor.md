# Doctor and models

## Check your computer

`smolscribe doctor` checks that your computer can record and process a session, and shows how to correct each problem. In the app, press `d` on the start screen.

```sh
smolscribe doctor
```

![The Doctor screen](screens/13-doctor.svg)

| Mark | What it means |
|---|---|
| `✓` | The check passed. |
| `!` | A warning. You can record, but there can be a problem. |
| `✗` | A failure. Correct it before you record. |
| `·` | smolscribe did not check this item. |

The command exits with code 1 if a check fails. A warning does not change the exit code.

### The checks

| Check | Problem | Fix |
|---|---|---|
| Platform | The computer is not a Mac with Apple silicon or a Linux x86_64 computer. | Use a different computer. |
| macOS | The version is older than 14.2, so it cannot record call audio. | Update macOS. |
| Microphone | The microphone does not start, or it records only silence. The usual reason is that your terminal app has no permission. | Turn on your terminal app in [Mac permissions](install.md#mac-permissions), or select a different microphone in Settings > Capture > Mic. |
| Output | The output device is speakers. | Use headphones. |
| System audio | Your terminal app has no permission to record the call. "Not asked yet" means that macOS did not ask you yet. | Turn on your terminal app in [Mac permissions](install.md#mac-permissions). |
| Disk | Less than 1 GB is free. | Free some disk space. One hour of a meeting uses about 700 MB. |
| ASR model | The speech model is not on your computer. | [Download the model](#download-a-model). |
| Ollama | Summaries are on, but Ollama does not run or does not have the model. | Run `ollama serve`, or `ollama pull` the model. |
| Ask | Ollama does not run, or does not have the model for [Ask your notes](ask.md). | Run `ollama serve`, or `ollama pull embeddinggemma`. |

The microphone check records one second of audio and does not keep it. Linux has [different audio checks](linux.md#doctor-on-linux).

## Download a model

Press `s` on the start screen to open the Models screen. `◆` marks the model that you use. `✓` marks each model that is on your computer.

![The Models screen](screens/15-models.svg)

| Model | Languages | Size | Runs on |
|---|---|---|---|
| `parakeet-tdt-0.6b-v3` | 25 European languages | 2.5 GB | Mac (default) |
| `parakeet-tdt-0.6b-v2` | English | 2.5 GB | Mac |
| `parakeet-tdt-1.1b` | English | 4.3 GB | Mac |
| `parakeet-tdt_ctc-110m` | English | 0.5 GB | Mac |
| `parakeet-tdt-0.6b-v3-onnx` | 25 European languages | 2.5 GB | Linux (default) |
| `nemotron-3.5-streaming` | 32 languages | 0.8 GB | Mac and Linux |

Select a model and press `Enter`. If the model is not on your computer, smolscribe downloads it. Then smolscribe uses that model. We test the default model the most, so use it if you are not sure.

To stop a download, press `Esc`. The next download starts from zero.

### Nemotron

Nemotron reads each part of the audio one time, so the live text shows sooner and does not change. The download is smaller. On Linux, Nemotron uses less CPU and memory than Parakeet. But its weights are 4-bit, so it can make more errors.

Nemotron runs on the CPU, also on a Mac.

### Speaker voices

The last row on the Models screen is not a speech model. It splits the call into voices, so you can [name all the lines of a voice at one time](review.md#voices). It is optional, and the download is about 33 MB.

In tests on 4 CPU cores, it added about 6 minutes of processing for each hour of a call. To turn it off and keep the model, use Settings > Transcription > **Voices**.

### Download with a command

smolscribe keeps the models in the Hugging Face cache, `~/.cache/huggingface/hub/`. You can also download them with the `hf` command. For the default model on a Mac, run:

```sh
uvx --from huggingface-hub hf download mlx-community/parakeet-tdt-0.6b-v3 config.json model.safetensors
```

For the default model on Linux, run:

```sh
uvx --from huggingface-hub hf download istupakov/parakeet-tdt-0.6b-v3-onnx config.json encoder-model.onnx encoder-model.onnx.data decoder_joint-model.onnx vocab.txt
```

If the command shows a warning about unauthenticated requests, ignore it.

## Delete a model

You need only the model that you use. To delete a different model, select it on the Models screen. Press `d`, then press `y`.

![Delete a model](screens/90-models-delete.svg)

You cannot delete the model that you use. First change to a different model. Other apps can use the same cache. If you delete a model that an app uses, the app must download it again.
