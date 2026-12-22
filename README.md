<p align="center">
  <img src="docs/assets/smol-write.svg" alt="Smol, the smolscribe mascot, writing a note" width="120">
</p>

<h1 align="center">smolscribe</h1>

<p align="center">
  <strong>Meetings in. Markdown out.</strong>
</p>

<p align="center">
  A tiny terminal app that records your mic and speakers,<br>
  transcribes the audio locally, and writes a Markdown note from your template.
</p>

<p align="center">
  <a href="https://smolscribe.dev">Website</a> ·
  <a href="https://docs.smolscribe.dev">Docs</a> ·
  <a href="#install">Install</a> ·
  <a href="#report-a-bug">Report a bug</a>
</p>

<p align="center">
  <img src="docs/screens/62-meeting-mascot.svg" alt="The recording screen with live text, a note, a bookmark, sound meters and Smol in the corner">
</p>

## Install

```sh
curl -fsSL https://smolscribe.dev/install.sh | sh
```

Then start the app:

```sh
smolscribe
```

You need one of these:

- A Mac with Apple silicon and macOS 14.2 or later.
- Linux on x86_64. Linux support is alpha and uses only the CPU. See [Linux](https://docs.smolscribe.dev/linux/).

The installer gets [uv](https://docs.astral.sh/uv/) if you do not have it, then installs smolscribe as a uv tool. To read the script before it runs:

```sh
curl -fsSL https://smolscribe.dev/install.sh -o install.sh
less install.sh
sh install.sh
```

Next, follow the [Quick start](https://docs.smolscribe.dev/quickstart/) to record your first meeting. To get a new version, run `smolscribe upgrade`.

## With you from hello to note

**Start.** Press `m` for a meeting or `v` for a voice note. A meeting records your mic and the call. A voice note records only your mic.

<img src="docs/screens/86-start-history.svg" alt="The start screen with recorded time, recent sessions and notes per day">

**Record.** Live text shows on the screen while you talk. Each key stamps the session clock:

| Key | Does |
| --- | --- |
| `n` | Adds a note in line with the transcript. |
| `b` | Bookmarks a moment with a short label. |
| `s` | Marks who speaks on the call. Tab completes names. |
| `m` | Mutes your mic. The call audio continues. |
| `p` | Pauses. Nothing records until you continue. |
| `space` | Stops the recording. |

**Transcribe.** After you stop, a local speech model transcribes the mic and the call. Your audio never leaves your computer.

<img src="docs/screens/23-processing.svg" alt="The processing screen with a progress bar for each channel">

**Review.** Label speakers, correct the text and move notes before you write the note.

<img src="docs/screens/31-review-labelled.svg" alt="The review screen with labelled speakers, a note and a bookmark">

**Write.** smolscribe writes a Markdown note into your folder or Obsidian vault. It never replaces a file that is already there.

<img src="docs/screens/24-written.svg" alt="The written screen with the path of the new note">

## Transcribed how you like it

A [Jinja template](https://docs.smolscribe.dev/templates/) sets the layout of each note. This is the default template:

```markdown
---
title: Release sync
date: 2026-12-14
duration: "00:04:12"
participants: [Paul, Sam, Priya]
source: smolscribe
---

## Key points

- [[#^t-00-16|00:00:16]] Note: Ask Sam for the review
- [[#^t-00-34|00:00:34]] Bookmark: Ship on Thursday

## Transcript

**Sam** `00:00:03`: Morning. Shall we start with the release?

**Paul** `00:00:15`: Great. And the Safari bug?

> [!note] Note at 00:00:16
> Ask Sam for the review
> ^t-00-16

**Sam** `00:00:24`: Still on it. It's the blob URL thing again.
```

Profiles write a new note for each session, or add each session to the end of one note, for example one note for each 1:1.

## Built for you

- **Local.** The speech model runs on your computer. smolscribe sends no audio and no text to a cloud service. See [Privacy](https://docs.smolscribe.dev/privacy/).
- **Files first.** Each session is a folder of WAV, JSON Lines and TOML files. While the audio is kept, you can process a session again at any time. See [Session files](https://docs.smolscribe.dev/session-files/).
- **Your words.** A dictionary corrects names and terms that the model gets wrong.
- **Summaries, if you want them.** A local [Ollama](https://ollama.com) model can add a summary to the note.
- **Your colours.** Pick a [theme](https://docs.smolscribe.dev/themes/) or write your own, or change any value in [Settings](https://docs.smolscribe.dev/settings/) (`c` on the start screen).

## Meet Smol

A little whimsy in your workday. Smol listens, writes and cheers you on. Make Smol a blob, a cat or an octopus, in the colour you like.

<img src="docs/screens/85-settings-mascot-octopus.svg" alt="The mascot settings with Smol as a teal octopus">

## Report a bug

1. Run `smolscribe doctor`. It checks your computer, the microphone, the disk, the speech model and Ollama, and it shows a fix for each problem.
2. If the problem stays, [open an issue](https://github.com/phalt/smolscribe/issues/new?template=bug_report.yml). Give the output of `smolscribe --version` and `smolscribe doctor`, and the steps that cause the problem.

Do not attach session audio or transcripts that have other people's words in them.

## Contribute

smolscribe is a small personal tool, so open an issue before you start a large change. Each change that adds a dependency needs an issue first.

Set up the project with [uv](https://docs.astral.sh/uv/) and `make`:

```sh
git clone https://github.com/phalt/smolscribe
cd smolscribe
make install   # installs the project and turns on the pre-push hook
uv run smolscribe
```

| Command | Does |
| --- | --- |
| `make check-fast` | Runs ruff, ty, import-linter, the docs build and the fast tests (about 20 s). CI runs this. |
| `make check` | Runs every check, with the app tests and the Linux test (about 9 min). The pre-push hook runs this. |
| `make format` | Formats the code and fixes lint. |
| `make e2e` | Starts the real app in a terminal with a test home folder. |
| `make docs-serve` | Serves the docs on your computer. |

Before you open a pull request:

- Read [AGENTS.md](AGENTS.md). It has the project rules.
- Make sure that `make check` passes. Do not push with `--no-verify`.
- Update the docs page for your change, and `CHANGELOG.md`. A change to the screens needs new screenshots from `make docs-media`.

## Licence

MIT. See [LICENSE](LICENSE).

smolscribe does not ship the speech models. They are NVIDIA Parakeet models with the CC BY 4.0 licence. See [Credits](https://docs.smolscribe.dev/credits/).
