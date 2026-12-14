# Install

## Requirements

- A Mac with Apple silicon, M1 or later.
- macOS 14.2 or later. System audio capture needs 14.2.
- [uv](https://docs.astral.sh/uv/). uv gets the correct Python version for you.
- About 3 GB of disk space for the speech model, and about 700 MB for each hour of a meeting.
- [Ollama](https://ollama.com), only if you want summaries.

## Install smolscribe

smolscribe is not on PyPI yet. Install it from GitHub:

```sh
uv tool install git+https://github.com/phalt/smolscribe
smolscribe --version
```

To update:

```sh
uv tool upgrade smolscribe
```

## Give your terminal the permissions

smolscribe runs in your terminal app, so the terminal app needs two permissions. Set them in System Settings > Privacy & Security:

- **Microphone**. macOS asks for this permission the first time you record.
- **Screen & System Audio Recording**, under **System Audio Recording Only**. macOS does not always ask for this permission. Add your terminal app by hand, then quit the terminal and open it again.

If the second permission is missing, the call audio is silent and macOS shows no error.

## Download the speech model

The speech model is about 2.5 GB. smolscribe never downloads it during a session. Download it one time:

1. Run `smolscribe`.
2. Press `s` to open the Models screen.
3. Press `Enter` on `parakeet-tdt-0.6b-v3`.

You can also download it with a command. See [Process a session](processing.md#before-you-process).

## Check your Mac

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
