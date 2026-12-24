# Linux

!!! warning "Linux support is alpha"
    Nobody has recorded a real call on a Linux desktop with smolscribe yet. Our test records a simulated call on Ubuntu 24.04, with PulseAudio and no sound card. We have not tested PipeWire, real sound cards or Bluetooth headsets. If you find a problem, [open an issue](https://github.com/phalt/smolscribe/issues).

smolscribe does the same work on Linux as on a Mac. It records your microphone and the call, and transcribes both on your CPU. It does not use a GPU.

## What you need

- A computer with an x86_64 processor. smolscribe does not run on ARM.
- PulseAudio, or PipeWire with `pipewire-pulse`. Ubuntu has PipeWire with `pipewire-pulse`.
- `parec` and `pactl`. They are in the `pulseaudio-utils` package on Debian, Ubuntu and Fedora, and in `libpulse` on Arch.
- 4 CPU cores or more for live text.
- About 3 GB of free memory.
- Headphones for calls. With speakers, your microphone records the call again, and the transcript has the call twice.

Then [install smolscribe](install.md). If `parec` or `pactl` is missing, the installer stops and shows the command that installs it. Run that command, then run the installer again.

Linux has no permission steps.

## What smolscribe records

The call channel records all the sound from your default output device, not only the call. Before a meeting, mute your music and your notifications.

smolscribe selects the output device when the recording starts. If you change the device during a recording, smolscribe continues to record the first device.

If the call audio is silent for the first 10 seconds, smolscribe shows a warning. If a call plays at that time, select its output as the default in your sound settings. Then start a new recording.

For the microphone, smolscribe uses the default source from your sound settings. To use a different one, go to Settings > Capture > **Mic**. The list shows the same names as `pactl list sources short`. If your microphone is not connected, smolscribe shows a warning and uses the default source.

smolscribe also shows a warning when the output device is speakers.

## Speech model

The Models screen has two models for Linux. To open it, press `s` on the start screen.

| Model | Download | Memory |
| --- | --- | --- |
| `parakeet-tdt-0.6b-v3-onnx`, the default | 2.5 GB | about 3 GB |
| `nemotron-3.5-streaming` | 0.8 GB | about 1 GB |

[Nemotron](doctor.md#nemotron) tells you the differences between the two models.

## CPU and memory

The transcription uses all the CPU cores but one. The free core records the audio and runs the app.

In our tests with Parakeet on 4 cores, most words showed 3 to 6 seconds after the speech. We have not tested computers with fewer cores.

If the live text is slow, go to Settings > Transcription and set **Chunk** to 3 seconds. The live text then shows a little later and uses less CPU. The final transcript does not change.

## Doctor on Linux

On Linux, `smolscribe doctor` does these checks in place of the macOS checks:

![The Doctor screen on Linux](screens/89-doctor-linux.svg)

| Check | Problem | Fix |
|---|---|---|
| Audio tools | `parec` or `pactl` is not on your `PATH`. | Install `pulseaudio-utils`. |
| Audio server | `pactl info` gets no answer. | Start PipeWire or PulseAudio. |
| Microphone | There is no microphone, it does not start, or it records only silence. | Connect the microphone, unmute it, or select a different one in Settings > Capture > Mic. |
| Output | The output device is speakers. | Use headphones. |
| Call audio | The output device has no monitor. | Select a different output device in your sound settings. |

The [other checks](doctor.md#the-checks) are the same as on a Mac.
