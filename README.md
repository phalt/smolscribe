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

Then run `smolscribe` and follow the [quick start](https://docs.smolscribe.dev/quickstart/).

smolscribe runs on Macs with Apple silicon and macOS 14.2 or later. It also runs on [Linux](https://docs.smolscribe.dev/linux/) on x86_64, but Linux support is alpha.

The installer uses [uv](https://docs.astral.sh/uv/), and installs it if you do not have it. You can [read the script first](https://docs.smolscribe.dev/install/#what-the-installer-does). To get a new version, run `smolscribe upgrade`.

## With you from hello to note

**Start.** Press `m` to record a meeting, or `v` for a voice note with only your microphone.

<img src="docs/screens/86-start-history.svg" alt="The start screen with recorded time, recent sessions and notes per day">

**Record.** Live text shows on the screen while people talk. Use one key to add a note, a bookmark or a name:

| Key | What it does |
| --- | --- |
| `n` | Add a note at this moment. |
| `b` | Bookmark it. |
| `s` | Name the person who speaks on the call. |
| `m` | Mute your microphone. The call audio continues. |
| `p` | Pause. smolscribe records nothing until you press `p` again. |
| `space` | Stop. |

**Transcribe.** When you stop, a speech model on your computer transcribes your microphone and the call. Your audio never leaves your computer.

<img src="docs/screens/23-processing.svg" alt="The processing screen with a progress bar for each channel">

**Review.** Name the speakers, correct the text and move your notes.

<img src="docs/screens/31-review-labelled.svg" alt="The review screen with labelled speakers, a note and a bookmark">

**Write.** smolscribe writes a Markdown note to your Obsidian vault, or to a different folder. It never replaces a file.

<img src="docs/screens/24-written.svg" alt="The written screen with the path of the new note">

## Transcribed how you like it

A [template](https://docs.smolscribe.dev/templates/) sets the layout of each note. A note can look like this:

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

You can keep all the sessions of a repeated meeting in [one note](https://docs.smolscribe.dev/config/#one-note-for-many-sessions), for example a 1:1 each week.

## Built for you

- **Local.** No cloud, no account, no telemetry. See [Privacy](https://docs.smolscribe.dev/privacy/).
- **Plain files.** Each session is a folder of plain text and WAV files. See [Session files](https://docs.smolscribe.dev/session-files/).
- **Your words.** A [dictionary](https://docs.smolscribe.dev/notes/#dictionary) corrects the names that the model gets wrong.
- **Summaries, if you want them.** A local [Ollama](https://ollama.com) model can [summarise a meeting](https://docs.smolscribe.dev/summary/), or [answer questions about old notes](https://docs.smolscribe.dev/ask/).
- **Your colours.** Select a [theme](https://docs.smolscribe.dev/themes/) or make your own.
- **In Obsidian.** An experimental [plugin](https://docs.smolscribe.dev/obsidian/) runs smolscribe in an Obsidian tab.

## Meet Smol

A little whimsy in your workday. Smol listens, writes and cheers you on, as a blob, a cat or an octopus.

<img src="docs/screens/85-settings-mascot-octopus.svg" alt="The mascot settings with Smol as a teal octopus">

## Report a bug

First, run `smolscribe doctor`. It checks your computer and shows how to correct each problem.

If the problem stays, [open an issue](https://github.com/phalt/smolscribe/issues/new?template=bug_report.yml). Give the steps that cause the problem, and the output of `smolscribe --version` and `smolscribe doctor`. Do not attach recordings or transcripts with the words of other people.

## Contribute

smolscribe is a small personal tool. Open an issue before you start a large change or add a dependency.

You need [uv](https://docs.astral.sh/uv/) and `make`:

```sh
git clone https://github.com/phalt/smolscribe
cd smolscribe
make install
uv run smolscribe
```

| Command | What it does |
| --- | --- |
| `make check-fast` | Runs lint, the type check, the docs build and the fast tests (about 20 seconds). CI runs this. |
| `make check` | Runs all the checks (about 9 minutes). The pre-push hook runs this before each push. |
| `make format` | Formats the code. |
| `make docs-serve` | Shows the docs on your computer. |

[AGENTS.md](AGENTS.md) has the project rules. If your change is visible to users, update the docs and `CHANGELOG.md`. For new screenshots, run `make docs-media`.

## Licence

MIT. See [LICENSE](LICENSE).

The speech models are separate downloads with their own licences. See [Credits](https://docs.smolscribe.dev/credits/).
