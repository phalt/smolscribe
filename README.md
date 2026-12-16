# smolscribe

Tiny TUI transcriber that writes templated notes from speech.

Status: pre-alpha. Docs: <https://docs.smolscribe.dev>. Build plan: [spec/plan.md](spec/plan.md).

## Install

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh
```

To read the script before it runs:

```sh
curl -fsSL https://smolscribe.dev/install.sh -o install.sh
less install.sh
sh install.sh
```

The installer runs on a Mac with Apple silicon and on Linux x86_64. Linux support is alpha and does not record yet. See [Linux](https://docs.smolscribe.dev/linux/).

smolscribe is not on PyPI yet. Until then, add `SMOLSCRIBE_SOURCE=git+https://github.com/phalt/smolscribe` before `sh`. See [Install](https://docs.smolscribe.dev/install/).

## Develop

```sh
uv sync
uv run pytest
uv run smolscribe --version
```

## Licence

MIT. See [LICENSE](LICENSE).
