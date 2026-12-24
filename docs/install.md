# Install

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh
```

## What you need

- A Mac with Apple silicon and macOS 14.2 or later, or [Linux on x86_64](linux.md) (alpha).
- 2.5 GB of disk space for the default speech model, and about 700 MB for each hour of a meeting.
- About 2 GB of free memory, or 3 GB on Linux.
- [Ollama](https://ollama.com), only if you want summaries or [Ask your notes](ask.md). Ollama needs more memory for its models.

## What the installer does

The installer checks your computer. It installs [uv](https://docs.astral.sh/uv/) if you do not have it. Then it installs smolscribe with uv. The `smolscribe` command goes in `~/.local/bin`. If that folder is not on your `PATH`, the installer shows the line to add to your shell profile.

The installer does not use `sudo`. It does not change your shell profile, your config or your sessions.

To read the script before you run it:

```sh
curl -fsSL https://smolscribe.dev/install.sh -o install.sh
less install.sh
sh install.sh
```

## Mac permissions

smolscribe runs in your terminal app, so your terminal app needs two permissions. Open System Settings > Privacy & Security, then turn on your terminal app in these two places:

- **Microphone**. macOS asks for this the first time you record.
- **Screen & System Audio Recording > System Audio Recording Only**. macOS does not always ask for this. If your terminal app is not in the list, add it. Then quit the terminal app and open it again.

Without the second permission, the recording of the call is silent, and macOS shows no error.

## Download a speech model

smolscribe never downloads a model during a session. Download one before your first meeting:

1. Run `smolscribe`.
2. Press `s` to open the Models screen.
3. Press `Enter` on `parakeet-tdt-0.6b-v3`. On Linux, the name is `parakeet-tdt-0.6b-v3-onnx`.

If you have less disk space, use a [smaller model](doctor.md#download-a-model). The smallest is 0.5 GB on a Mac and 0.8 GB on Linux.

Then check your computer:

```sh
smolscribe doctor
```

If a check fails, [doctor](doctor.md) shows how to correct the problem. If all the checks pass, go to the [quick start](quickstart.md).

## Update

```sh
smolscribe upgrade
```

You can also run the installer again. Your config and your sessions do not change.

smolscribe does not look for new versions by itself.

## Remove smolscribe

```sh
uv tool uninstall smolscribe
```

This command does not delete your files. To delete them, remove these folders:

- `~/.local/share/smolscribe/sessions/`, your recordings and transcripts
- `~/.config/smolscribe/`, your config
- The speech models, in `~/.cache/huggingface/hub/`. Each folder name starts with `models--` and ends with the name of the model. Other apps can use this folder, so delete only the models that you know.

## Other ways to install

To install with uv, and not with the installer:

```sh
uv tool install --python 3.12 smolscribe
```

To install a specific version:

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh -s -- 0.1.0
```

`smolscribe upgrade` then keeps that version. To get the newest version, run the installer again with no version.

To install from a Git URL or a local folder:

```sh
SMOLSCRIBE_SOURCE=~/code/smolscribe sh install.sh
```
