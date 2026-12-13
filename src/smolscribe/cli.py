import queue
import sys
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from smolscribe import __version__
from smolscribe.capture.base import open_source
from smolscribe.capture.recorder import PERMISSION_HINT, NamedSource, Recorder, RecordError
from smolscribe.model import Consent
from smolscribe.platform import UnsupportedPlatformError, default_sources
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
