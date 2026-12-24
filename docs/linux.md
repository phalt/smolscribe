# Linux

!!! warning "Linux support is alpha"
    Nobody has recorded a real call on a Linux desktop with smolscribe. The values on this page come from tests on a cloud computer with Ubuntu 24.04, 4 CPU cores and no sound card. Before each push to the repository, a test records a simulated call on PulseAudio with the real speech model, from the recording to the note in the vault.

    The test does not use PipeWire, a sound card or a Bluetooth headset. If smolscribe does not work on your Linux computer, [open an issue](https://github.com/phalt/smolscribe/issues).

smolscribe on Linux records the same two channels as on the Mac: your microphone and the call audio. It uses the same Parakeet speech model, on the CPU.

## What you need

- Linux on x86_64. smolscribe does not run on Linux on ARM.
- PipeWire with `pipewire-pulse`, or PulseAudio. Ubuntu has PipeWire with `pipewire-pulse`.
- `parec` and `pactl`. They are in the `pulseaudio-utils` package on Debian, Ubuntu and Fedora, and in `libpulse` on Arch.
- 4 CPU cores or more for live text. See [CPU and memory](#cpu-and-memory).
- About 3 GB of free memory while smolscribe records or transcribes.
- About 2.5 GB of disk space for the speech model, and about 700 MB for each hour of a meeting.
- Headphones for calls. With speakers, the microphone records the call audio again, and the transcript has the call twice.
- [Ollama](https://ollama.com), only if you want summaries.

smolscribe does not use a GPU on Linux.

## Install smolscribe

The installer is the same on Linux and on the Mac:

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh
```

On Linux, the installer stops if `parec` or `pactl` is missing. It shows the command that installs them for your distribution, for example:

```sh
sudo apt install pulseaudio-utils
```

The installer does not use `sudo`. You run the package command yourself, then you run the installer again. If `~/.local/bin` is not on your `PATH`, the installer shows the line to add to `~/.bashrc`. See [Install](install.md) for each step.

Linux has no permission steps. Any program of your user can record the microphone and the call audio.

## How smolscribe records

smolscribe runs `parec` for each channel and reads the audio from it. `parec` talks to PulseAudio, or to PipeWire through `pipewire-pulse`.

| Channel | What smolscribe records |
|---|---|
| Microphone | The PulseAudio source in `capture.mic_device`. `default` is the default source of your sound settings. |
| Call audio | The monitor of the default output device. The monitor is a copy of all the sound that the output device plays. |

smolscribe reads the default output device when the recording starts. If you change the output device during a recording, smolscribe continues to record the monitor of the first device.

If the call audio is silent for the first 10 seconds, smolscribe warns you. If a call plays at that time, pick its output as the default in the sound settings, then start a new recording.

The call audio channel records all the sound on the output device, not only the call app. Mute other apps, such as music or notification sounds, before a meeting.

### Pick a microphone

In the app, press `c`, then go to Capture, Mic. The list shows the PulseAudio sources from `pactl list sources short`. smolscribe does not show the `.monitor` sources in this list. If the microphone in `capture.mic_device` is not connected, smolscribe records the default source and shows a warning. See [Settings in the app](settings.md#microphone).

To see the source names in a terminal:

```sh
pactl list sources short
```

### Speakers

smolscribe finds speakers from the active port of the default output device. If the port name contains `speaker`, for example `analog-output-speaker`, smolscribe warns you to use headphones.

## Speech model

On Linux, smolscribe uses the `onnx-parakeet` backend. It runs the Parakeet TDT 0.6B v3 model through onnx-asr and ONNX Runtime on the CPU. The model is `istupakov/parakeet-tdt-0.6b-v3-onnx`, with full-precision weights. The download is about 2.5 GB.

smolscribe never downloads the model during a session. To download it, press `s` on the start screen, or run this command:

```sh
uvx --from huggingface-hub hf download istupakov/parakeet-tdt-0.6b-v3-onnx config.json encoder-model.onnx encoder-model.onnx.data decoder_joint-model.onnx vocab.txt
```

Linux has two models: this Parakeet model and the Nemotron streaming model. The Nemotron model is a 0.8 GB download and uses about 1 GB of memory. See [Nemotron](processing.md#nemotron). The Mac Parakeet models use MLX, and MLX on a CPU is too slow. See [Process a session](processing.md#linux).

## CPU and memory

ONNX Runtime uses all the CPU cores but one. The free core runs `parec`, writes the WAV files and runs the app.

The live text test on the 4-core cloud computer played 3 minutes of speech at real speed on both channels. "Call" has one channel that speaks at a time. "Nonstop" has both channels that speak all the time.

| Value | Result |
|---|---|
| Live text, call, 3 threads | Keeps up |
| Live text, nonstop, 3 threads | Keeps up. The CPU is busy for 82% of the time |
| Live text, nonstop, 2 threads | Falls behind by 17 seconds in 3 minutes |
| Time from speech to live text, call | 3.3 s for half of the words, 6.2 s for 9 words in 10 |
| Word error rate of live text | Call 4%, nonstop 13% |
| One live pass of 12 s of audio, 4 threads | 0.69 s |
| Peak memory | 3.0 GB |

The transcription after the meeting is not measured with the full-precision weights yet.

A computer with fewer than 4 cores is not tested. If the live text falls behind, set **Chunk** to 3 seconds in Settings, Transcription, or set `chunk_s = 3.0` in the `[live]` table. The live text then shows later, but uses less CPU. The transcript after the meeting is not changed by this value.

## Doctor on Linux

On Linux, `smolscribe doctor` and the Doctor screen do these checks in place of the macOS checks:

![The Doctor screen on Linux](screens/89-doctor-linux.svg)

| Check | Fails or warns when | Fix |
|---|---|---|
| Audio tools | `parec` or `pactl` is not on your `PATH`. | Install `pulseaudio-utils`. |
| Audio server | `pactl info` does not get an answer. | Start PipeWire or PulseAudio. |
| Microphone | There is no microphone source, the microphone does not start, or one second of recording is all zeros. If the microphone in `capture.mic_device` is not connected, the check warns. | Connect a microphone, or pick one in Settings, Capture, Mic. Unmute a silent microphone. |
| Output | The active port of the default output device is speakers. This check runs only when the Microphone check passes. | Use headphones. |
| Call audio | The default output device has no monitor. | Pick an output device in the sound settings. |

The Disk, ASR model and Ollama checks are the same as on the Mac. See [Doctor and models](doctor.md).
