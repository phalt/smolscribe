# Install

## Requirements

- A Mac with Apple silicon, M1 or later.
- macOS 14.2 or later. System audio capture needs 14.2.
- [uv](https://docs.astral.sh/uv/). The installer installs uv if it is not on your computer. uv gets the correct Python version for you.
- About 3 GB of disk space for the speech model, and about 700 MB for each hour of a meeting.
- About 2 GB of free memory while smolscribe records or transcribes. Ollama needs more memory for its model.
- [Ollama](https://ollama.com), only if you want summaries.

### Linux requirements

!!! warning "Linux is not supported yet"
    Linux support is not complete. On Linux, the installer stops with `smolscribe does not support Linux yet.` To test smolscribe on Linux, set `SMOLSCRIBE_SOURCE`. See [Install from a different source](#install-from-a-different-source). `smolscribe doctor` then shows `linux-x86_64 is not supported yet`.

- Linux on x86_64. smolscribe does not run on Linux on ARM.
- PipeWire with `pipewire-pulse`, or PulseAudio. Ubuntu has PipeWire.
- `parec` and `pactl`. They are in the `pulseaudio-utils` package on Debian, Ubuntu and Fedora, and in `libpulse` on Arch.
- Headphones for calls. If you use speakers, the microphone records the call audio again.

## Install smolscribe

Run the installer in your terminal:

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh
```

!!! warning "Not on PyPI yet"
    The installer gets smolscribe from PyPI. smolscribe is not on PyPI yet, so the installer stops with an error. Until the first release, install from GitHub:

    ```sh
    curl -fsSL https://smolscribe.dev/install.sh | SMOLSCRIBE_SOURCE=git+https://github.com/phalt/smolscribe sh
    ```

The installer does these steps:

1. It stops if the computer is not a Mac with Apple silicon or Linux on x86_64. On a Mac, it stops if macOS is before 14.2. On Linux, it stops if `SMOLSCRIBE_SOURCE` is not set.
2. On Linux, it stops if `parec` or `pactl` is missing. It shows the command that installs them for your distribution, for example `sudo apt install pulseaudio-utils` on Ubuntu.
3. It installs [uv](https://docs.astral.sh/uv/) with the official uv installer, if uv is not on your computer. It shows the command before it runs it.
4. It runs `uv tool install --upgrade --python 3.12 smolscribe`. The `smolscribe` command goes in `~/.local/bin`.
5. It shows the line to add to your shell profile if `~/.local/bin` is not on your `PATH`. For bash, this file is `~/.bash_profile` on a Mac and `~/.bashrc` on Linux.
6. It shows the next steps.

The installer does not use `sudo`. It does not change your shell profile. It does not delete your config or your sessions. On Linux, you run the package command yourself.

### Read the script first

You do not have to send the script directly to `sh`. Download it, read it, then run it:

```sh
curl -fsSL https://smolscribe.dev/install.sh -o install.sh
less install.sh
sh install.sh
```

### Install a specific version

Give the version after `sh -s --`:

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh -s -- 0.1.0
```

### Install from a different source

Set `SMOLSCRIBE_SOURCE` to a source that `uv tool install` accepts, for example a Git URL or a local folder:

```sh
SMOLSCRIBE_SOURCE=~/code/smolscribe sh install.sh
```

You cannot give a version and `SMOLSCRIBE_SOURCE` together.

### Install with uv

If you already use uv, you can install smolscribe without the installer:

```sh
uv tool install --python 3.12 smolscribe
```

### Update

Run this command:

```sh
smolscribe upgrade
```

It runs `uv tool upgrade smolscribe`. You can also run the installer again. Both keep your config and your sessions.

If you installed a specific version, `smolscribe upgrade` keeps that version. To get the newest version, run the installer again with no version.

smolscribe does not look for new versions by itself. It sends nothing to the internet unless you tell it to.

## Give your terminal the permissions

Linux has no permission steps. On a Mac, smolscribe runs in your terminal app, so the terminal app needs two permissions. Set them in System Settings > Privacy & Security:

- **Microphone**. macOS asks for this permission the first time you record.
- **Screen & System Audio Recording**, under **System Audio Recording Only**. macOS does not always ask for this permission. Add your terminal app by hand, then quit the terminal and open it again.

If the second permission is missing, the call audio is silent and macOS shows no error.

## Download the speech model

The speech model is about 2.5 GB. smolscribe never downloads it during a session. Download it one time:

1. Run `smolscribe`.
2. Press `s` to open the Models screen.
3. Press `Enter` on `parakeet-tdt-0.6b-v3`.

You can also download it with a command. See [Process a session](processing.md#before-you-process).

## Check your computer

```sh
smolscribe doctor
```

Each check shows `✓` when it passes. A failed check shows its fix. See [Doctor and models](doctor.md).

## Remove smolscribe

```sh
uv tool uninstall smolscribe
```

This does not delete your sessions, your config or the speech model. Delete these folders by hand if you do not need them:

- `~/.local/share/smolscribe/sessions/`
- `~/.config/smolscribe/`
- `~/.cache/huggingface/hub/models--mlx-community--parakeet-tdt-0.6b-v3/`
