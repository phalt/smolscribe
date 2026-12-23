import os
import queue
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import replace as replace_fields
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from smolscribe import __version__, api, config, doctor, templates_cli, upgrade, wrapup
from smolscribe.asr.base import ModelMissingError, open_splitter, open_transcriber
from smolscribe.asr.cache import model_on_disk
from smolscribe.asr.catalog import VOICES
from smolscribe.asr.dictionary import Dictionary
from smolscribe.capture.base import SPEAKERS_WARNING, open_source, speakers_on
from smolscribe.capture.recorder import PERMISSION_HINT, NamedSource, Recorder, RecordError
from smolscribe.model import Consent
from smolscribe.platform import UnsupportedPlatformError, default_sources, require_supported
from smolscribe.process.pipeline import NoAudioError, channel_wavs, keep_reviewed_transcript, transcribe_session
from smolscribe.process.voices import update_voices
from smolscribe.summary.base import SummaryError

PAUSE_COMMAND = "/p"
BOOKMARK_COMMAND = "/b"
SPEAKER_COMMAND = "/s"
HELP = (
    f"Type a note and press Enter. {BOOKMARK_COMMAND} <label> adds a bookmark. {SPEAKER_COMMAND} <name> sets who "
    f"speaks on the call audio. {PAUSE_COMMAND} pauses and resumes. Ctrl-C stops."
)
POLL_S = 0.5
SYMBOLS = {"ok": "✓", "warn": "!", "fail": "✗", "info": "·"}
SESSIONS_HELP = "The folder that holds the session folders. The default is general.sessions_dir in the config."

app = typer.Typer()
app.add_typer(templates_cli.app, name="templates")


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"smolscribe {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", callback=_print_version, is_eager=True, help="Show the version and exit."),
    ] = False,
    vault: Annotated[
        Path | None,
        typer.Option(
            envvar=config.VAULT_ENV,
            help="Use this vault for this run, not general.vault. The config file does not change.",
            show_default=False,
        ),
    ] = None,
) -> None:
    """Tiny TUI transcriber that writes templated notes from speech. With no command, it opens the app."""
    if vault is not None:
        folder = vault.expanduser().absolute()
        if not folder.is_dir():
            typer.echo(f"Error: the vault folder {vault} does not exist.", err=True)
            raise typer.Exit(1)
        os.environ[config.VAULT_ENV] = str(folder)
    if ctx.invoked_subcommand is not None:
        return
    try:
        backend = wrapup.Backend()
    except config.FormatError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    # Textual loads only for the app, so `import smolscribe` and the other commands do not need it.
    from smolscribe.tui.app import SmolscribeApp

    SmolscribeApp(backend).run()


@app.command()
def record(
    sessions: Annotated[Path | None, typer.Option(help=SESSIONS_HELP, show_default=False)] = None,
    mic_only: Annotated[
        bool, typer.Option("--mic-only", help="A voice note: record only the microphone, with no consent questions.")
    ] = False,
) -> None:
    """Record the microphone and the system audio until Ctrl-C.

    Type a note and press Enter to save it with the session time. Type /p and press Enter to pause or resume.
    """
    try:
        names = default_sources()
        settings = config.load()
        root = sessions or settings.general.sessions_path
    except (UnsupportedPlatformError, config.FormatError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    consent = None
    if mic_only:
        del names["system"]
    else:
        if not typer.confirm("Do all participants in this meeting consent to being recorded?"):
            raise typer.Exit(1)
        if not typer.confirm("Do you have the right to record this session, under your workplace policy and the law?"):
            raise typer.Exit(1)
        consent = Consent(confirmed_at=datetime.now().astimezone(), participants_consent=True, self_confirmed=True)
    session = api.Session.create(root, datetime.now().astimezone(), consent)
    device = settings.capture.mic_device
    recorder = Recorder(session, {ch: NamedSource(name, open_source(name, device)) for ch, name in names.items()})
    warnings = [SPEAKERS_WARNING] if not mic_only and settings.capture.warn_speakers and speakers_on() else []
    try:
        for warning in warnings + recorder.start():
            typer.echo(f"Warning: {warning}", err=True)
    except RecordError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    typer.echo(f"Recording to {session.path}")
    typer.echo(HELP)
    try:
        run(recorder, _stdin_lines(), typer.echo)
    except KeyboardInterrupt:
        pass
    except RecordError as error:
        typer.echo(f"Error: {error}", err=True)
    finally:
        recorder.stop()
    if recorder.system_heard_sound is False:
        typer.echo(f"Note: system.wav holds no sound. {PERMISSION_HINT}", err=True)
    typer.echo(f"Saved {session.path}")


@app.command()
def process(
    session: Annotated[str, typer.Argument(help="A session folder, or a session id in the sessions folder.")],
    sessions: Annotated[Path | None, typer.Option(help=SESSIONS_HELP, show_default=False)] = None,
    user_name: Annotated[
        str | None, typer.Option(help="Your name for the mic channel. The default is general.user_name.")
    ] = None,
    replace: Annotated[
        list[str] | None,
        typer.Option(
            help='A dictionary replacement, for example "nim bus=Nimbus", added to the config. Use it again for more.'
        ),
    ] = None,
    summary: Annotated[
        bool | None,
        typer.Option(
            "--summary/--no-summary",
            help="Make a summary with Ollama. The default is on when llm.enabled and the profile's summary are true.",
            show_default=False,
        ),
    ] = None,
) -> None:
    """Transcribe a session, then write transcript.jsonl and note.md in the session folder. With the speaker voices
    model and asr.voices on, it also splits the call into voices."""
    try:
        settings = config.load()
        folder = _session_folder(session, sessions or settings.general.sessions_path)
        dictionary = Dictionary(
            settings.dictionary.terms, {**settings.dictionary.replace, **_replacements(replace or [])}
        )
        if user_name is not None:
            settings = replace_fields(settings, general=replace_fields(settings.general, user_name=user_name))
        require_supported()
        for warning in dictionary.warnings():
            typer.echo(f"Warning: {warning}", err=True)
        if folder.is_unfinished():
            typer.echo("Warning: the recording did not stop normally. smolscribe uses the audio up to the crash.")
        typer.echo(f"Loading the {settings.asr.backend} model {settings.asr.model}.")
        transcriber = open_transcriber(settings.asr.backend, settings.asr.model)
        typer.echo(f"Transcribing {', '.join(p.name for p in channel_wavs(folder).values())}.")
        kept = keep_reviewed_transcript(folder)
        if kept is not None:
            typer.echo(f"Warning: the transcript had review edits. smolscribe copied it to {kept}.", err=True)
        started = time.monotonic()
        utterances = transcribe_session(folder, transcriber, dictionary, datetime.now().astimezone())
        voices = settings.asr.voices and (folder.voices_path.is_file() or model_on_disk(VOICES.repo))
        if voices and update_voices(folder, open_splitter if model_on_disk(VOICES.repo) else None):
            voices = {u.voice for u in folder.read_transcript() if u.voice is not None}
            typer.echo(f"Found {len(voices)} voices on the call.")
    except (FileNotFoundError, ValueError, UnsupportedPlatformError, ModelMissingError, NoAudioError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    typer.echo(f"Wrote {len(utterances)} utterances to {folder.transcript_path} in {time.monotonic() - started:.0f} s.")
    profile = settings.profile(api.default_profile(folder, settings))
    wants_summary = settings.llm.enabled and profile.summary if summary is None else summary
    if wants_summary:
        try:
            _summarise(folder, settings)
        except SummaryError as error:
            typer.echo(f"Warning: no new summary. {error}", err=True)
    folder.write_note(api.render(folder, settings=settings))
    typer.echo(f"Wrote {folder.note_path}")


@app.command(name="doctor")
def doctor_command() -> None:
    """Check the Mac, the permissions, the disk, the ASR model and Ollama. Exits with 1 when a check blocks."""
    try:
        checks = doctor.run(config.load())
    except config.FormatError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    width = max(len(check.name) for check in checks)
    for check in checks:
        typer.echo(f"{SYMBOLS[check.status]} {check.name:<{width}}  {check.value}")
        if check.fix and check.status != "ok":
            typer.echo(f"  {'':<{width}}  {check.fix}")
    if doctor.blocking(checks):
        raise typer.Exit(1)


@app.command(name="upgrade")
def upgrade_command() -> None:
    """Upgrade smolscribe to the newest version with uv."""
    try:
        code = upgrade.run()
    except upgrade.UpgradeError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    raise typer.Exit(code)


@app.command()
def summarise(
    session: Annotated[str, typer.Argument(help="A session folder, or a session id in the sessions folder.")],
    sessions: Annotated[Path | None, typer.Option(help=SESSIONS_HELP, show_default=False)] = None,
    model: Annotated[
        str | None, typer.Option(help="The Ollama model. The default is llm.model.", show_default=False)
    ] = None,
    num_ctx: Annotated[
        int | None,
        typer.Option(min=1, help="The context size in tokens. The default is llm.num_ctx.", show_default=False),
    ] = None,
) -> None:
    """Summarise a session with Ollama, then write summary.md, labels.toml and note.md in the session folder."""
    try:
        settings = config.load()
        folder = _session_folder(session, sessions or settings.general.sessions_path)
        if not folder.transcript_path.is_file():
            raise FileNotFoundError(f"{folder.path} has no transcript.jsonl. Run smolscribe process first.")
        llm = replace_fields(
            settings.llm,
            model=settings.llm.model if model is None else model,
            num_ctx=settings.llm.num_ctx if num_ctx is None else num_ctx,
        )
        _summarise(folder, replace_fields(settings, llm=llm))
    except (FileNotFoundError, ValueError, SummaryError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    folder.write_note(api.render(folder, settings=settings))
    typer.echo(f"Wrote {folder.note_path}")


def _summarise(folder: api.Session, settings: config.Config) -> None:
    if settings.llm.model:
        typer.echo(f"Summarising with {settings.llm.model}, num_ctx {settings.llm.num_ctx}.")
    started = time.monotonic()
    result = api.summarise(folder, settings=settings, on_text=lambda text: typer.echo(text, nl=False))
    typer.echo()
    tokens = "" if result.prompt_tokens is None else f" The prompt was {result.prompt_tokens} tokens."
    typer.echo(f"Wrote {folder.summary_path} in {time.monotonic() - started:.0f} s.{tokens}")
    if settings.llm.title_and_tags:
        _suggest_labels(folder, settings)


def _suggest_labels(folder: api.Session, settings: config.Config) -> None:
    try:
        labels = api.suggest_labels(folder, settings=settings)
    except SummaryError as error:
        typer.echo(f"Warning: no title or tags. {error}", err=True)
        return
    if labels.title:
        used = "" if folder.read_meta().session.title is None else " (not used: the session has a title)"
        typer.echo(f"Title: {labels.title}{used}")
    typer.echo(f"Tags: {', '.join(labels.tags) or 'none'}")
    typer.echo(f"Wrote {folder.labels_path}")


def _session_folder(session: str, sessions: Path) -> api.Session:
    path = Path(session).expanduser()
    return api.Session.open(path if path.is_dir() else sessions / session)


def _replacements(pairs: list[str]) -> dict[str, str]:
    replacements = {}
    for pair in pairs:
        source, sep, target = pair.partition("=")
        if not sep or not source.strip() or not target.strip():
            raise ValueError(f"--replace needs SOURCE=TARGET, got {pair!r}")
        replacements[source.strip()] = target.strip()
    return replacements


def run(recorder: Recorder, lines: "queue.Queue[str]", echo: Callable[[str], object]) -> None:
    """Runs until KeyboardInterrupt. RecordError stops it too."""
    while True:
        try:
            line = lines.get(timeout=POLL_S).strip()
        except queue.Empty:
            line = ""
        if line == PAUSE_COMMAND:
            if recorder.paused:
                recorder.resume()
                echo("Resumed.")
            else:
                recorder.pause()
                echo(f"Paused. The audio is off the record. Type {PAUSE_COMMAND} to resume.")
        elif line.startswith("/"):
            _command(recorder, line, echo)
        elif line:
            recorder.note(line)
        for warning in recorder.check():
            echo(f"\nWarning: {warning}")


def _command(recorder: Recorder, line: str, echo: Callable[[str], object]) -> None:
    command, _, text = line.partition(" ")
    text = text.strip()
    if command not in (BOOKMARK_COMMAND, SPEAKER_COMMAND):
        echo(f"Unknown command {command}. {HELP}")
    elif not text:
        echo(
            f"{command} needs text after it, for example: {BOOKMARK_COMMAND} Decision on pricing, {SPEAKER_COMMAND} Sam"
        )
    elif command == BOOKMARK_COMMAND:
        recorder.bookmark(text)
        echo(f"Bookmark: {text}")
    else:
        recorder.speaker(text)
        echo(f"Speaker on the call audio: {text}")


def _stdin_lines() -> "queue.Queue[str]":
    lines: queue.Queue[str] = queue.Queue()

    def read() -> None:
        for line in sys.stdin:
            lines.put(line)

    threading.Thread(target=read, name="stdin", daemon=True).start()
    return lines
