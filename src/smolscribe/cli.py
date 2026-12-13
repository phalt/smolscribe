import queue
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from smolscribe import __version__
from smolscribe.asr.base import ModelMissingError, open_transcriber
from smolscribe.asr.dictionary import Dictionary
from smolscribe.capture.base import open_source
from smolscribe.capture.recorder import PERMISSION_HINT, NamedSource, Recorder, RecordError
from smolscribe.model import Consent
from smolscribe.platform import UnsupportedPlatformError, default_sources, default_transcriber
from smolscribe.process.pipeline import NoAudioError, channel_wavs, keep_reviewed_transcript, transcribe_session
from smolscribe.render.render import render_session
from smolscribe.store.session import Session

SESSIONS = Path("~/.local/share/smolscribe/sessions").expanduser()
PAUSE_COMMAND = "/p"
BOOKMARK_COMMAND = "/b"
SPEAKER_COMMAND = "/s"
HELP = (
    f"Type a note and press Enter. {BOOKMARK_COMMAND} <label> adds a bookmark. {SPEAKER_COMMAND} <name> sets who "
    f"speaks on the call audio. {PAUSE_COMMAND} pauses and resumes. Ctrl-C stops."
)
POLL_S = 0.5
DEFAULT_USER_NAME = "Me"

app = typer.Typer(no_args_is_help=True)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"smolscribe {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_print_version, is_eager=True, help="Show the version and exit."),
    ] = False,
) -> None:
    """Tiny TUI transcriber that writes templated notes from speech."""


@app.command()
def record(
    sessions: Annotated[Path, typer.Option(help="The folder that holds the session folders.")] = SESSIONS,
    mic_only: Annotated[
        bool, typer.Option("--mic-only", help="A voice note: record only the microphone, with no consent questions.")
    ] = False,
) -> None:
    """Record the microphone and the system audio until Ctrl-C.

    Type a note and press Enter to save it with the session time. Type /p and press Enter to pause or resume.
    """
    try:
        names = default_sources()
    except UnsupportedPlatformError as error:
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
    session = Session.create(sessions, datetime.now().astimezone(), consent)
    recorder = Recorder(session, {channel: NamedSource(name, open_source(name)) for channel, name in names.items()})
    try:
        for warning in recorder.start():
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
    session: Annotated[str, typer.Argument(help="A session folder, or a session id in --sessions.")],
    sessions: Annotated[Path, typer.Option(help="The folder that holds the session folders.")] = SESSIONS,
    user_name: Annotated[str, typer.Option(help="Your name in the transcript, for the mic channel.")] = (
        DEFAULT_USER_NAME
    ),
    replace: Annotated[
        list[str] | None,
        typer.Option(help='A dictionary replacement, for example "crack end=Kraken". Use it again for more.'),
    ] = None,
) -> None:
    """Transcribe a session, then write transcript.jsonl and note.md in the session folder."""
    try:
        folder = _session_folder(session, sessions)
        dictionary = Dictionary(replace=_replacements(replace or []))
        backend = default_transcriber()
        for warning in dictionary.warnings():
            typer.echo(f"Warning: {warning}", err=True)
        if folder.is_unfinished():
            typer.echo("Warning: the recording did not stop normally. smolscribe uses the audio up to the crash.")
        typer.echo(f"Loading the {backend} model.")
        transcriber = open_transcriber(backend)
        typer.echo(f"Transcribing {', '.join(p.name for p in channel_wavs(folder).values())}.")
        kept = keep_reviewed_transcript(folder)
        if kept is not None:
            typer.echo(f"Warning: the transcript had review edits. smolscribe moved it to {kept}.", err=True)
        started = time.monotonic()
        utterances = transcribe_session(folder, transcriber, dictionary, datetime.now().astimezone())
    except (FileNotFoundError, ValueError, UnsupportedPlatformError, ModelMissingError, NoAudioError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error
    typer.echo(f"Wrote {len(utterances)} utterances to {folder.transcript_path} in {time.monotonic() - started:.0f} s.")
    folder.write_note(render_session(folder, user_name=user_name))
    typer.echo(f"Wrote {folder.note_path}")


def _session_folder(session: str, sessions: Path) -> Session:
    path = Path(session).expanduser()
    return Session.open(path if path.is_dir() else sessions / session)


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
