"""What the screens need from `smolscribe.api`. `api.Recordings` is the real one, and the tests give a fake."""

from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal, Protocol

from smolscribe.ask.index import Hit
from smolscribe.ask.service import Answer
from smolscribe.config import Config, FormatError, MascotConfig, Palette
from smolscribe.model import AsrModel, Bookmark, Channel, Check, Consent, LiveLine, Mute, Note, Pause, SpeakerMark
from smolscribe.review import Deleted, Labelled, Timeline
from smolscribe.sessions import Expired, SessionRow
from smolscribe.templates import Seeded
from smolscribe.wrapup import Choices, ProfileChoice, Step, Summarised, Written

Mode = Literal["meeting", "voice_note"]
LiveState = Literal["loading", "on", "off", "failed"]


class Status(Protocol):
    @property
    def state(self) -> str:
        """ "loading", "on", "off" or "failed"."""
        ...

    @property
    def message(self) -> str: ...


@dataclass(frozen=True)
class LiveStatus:
    state: LiveState
    message: str = ""


class Recording(Protocol):
    @property
    def path(self) -> Path: ...

    @property
    def voice_note(self) -> bool: ...

    @property
    def paused(self) -> bool: ...

    @property
    def muted(self) -> bool: ...

    def elapsed(self) -> float: ...

    def levels(self) -> dict[Channel, float]:
        """From 0.0 (silence) to 1.0 (full scale), for each channel that records."""
        ...

    def note(self, text: str) -> Note: ...

    def bookmark(self, label: str) -> Bookmark: ...

    def speaker(self, name: str) -> SpeakerMark: ...

    def recent_speakers(self) -> list[str]:
        """Speaker names from this session and past sessions, most recent first."""
        ...

    def pause(self) -> Pause: ...

    def resume(self) -> Pause: ...

    def mute(self) -> Mute: ...

    def unmute(self) -> Mute: ...

    def check(self) -> list[str]:
        """New warnings. Raises RuntimeError when the recording cannot continue."""
        ...

    def live_status(self) -> Status: ...

    def live_lines(self) -> list[LiveLine]:
        """The final lines since the last call."""
        ...

    def live_drafts(self) -> dict[Channel, str]:
        """The words that the next pass can still change, for each channel."""
        ...

    def stop(self) -> None: ...


class WrapUp(Protocol):
    """One stopped session, from the wizard to the note in the vault."""

    @property
    def path(self) -> Path: ...

    @property
    def duration(self) -> float: ...

    @property
    def channels(self) -> list[Channel]:
        """The channels with a WAV file."""
        ...

    @property
    def voices(self) -> bool:
        """The voice split runs after the transcript (D54)."""
        ...

    @property
    def profiles(self) -> list[ProfileChoice]: ...

    @property
    def ask_keep_audio(self) -> bool: ...

    @property
    def retention_days(self) -> int: ...

    @property
    def summary_ready(self) -> bool:
        """True when the summary step can run."""
        ...

    @property
    def auto_title(self) -> bool:
        """True when Ollama names a note that has no title (D59)."""
        ...

    def defaults(self) -> Choices: ...

    def folders(self) -> list[str]:
        """The folders in the vault, relative to it."""
        ...

    def notes(self, folder: str) -> list[str]:
        """The note names in a vault folder, newest first."""
        ...

    def model_ready(self) -> bool: ...

    def save(self, choices: Choices) -> None:
        """Writes the choices to `meta.toml`."""
        ...

    def transcribe(self, choices: Choices, progress: Callable[[Step, float], None]) -> None:
        """Runs in a thread. `progress` gets a fraction from 0.0 to 1.0, and raises `Cancelled` to stop."""
        ...

    def review(self) -> "Review": ...

    def summarise(self, choices: Choices, progress: Callable[[Step, float], None]) -> Summarised:
        """Runs in a thread, after review. Does nothing when `choices.summary` is false."""
        ...

    def write(
        self, choices: Choices, progress: Callable[[Step, float], None], summarised: Summarised | None = None
    ) -> Written:
        """Runs in a thread, after `summarise`."""
        ...


class Review(Protocol):
    """Labels, text edits, notes and deletes of one transcribed session (D27). Each change goes to disk at once."""

    @property
    def user_name(self) -> str: ...

    def timeline(self) -> Timeline: ...

    def names(self) -> list[str]:
        """Names for the label prompt, this session first."""
        ...

    def label(self, ids: Collection[str], speaker: str) -> Labelled: ...

    def suggestions(self) -> dict[str, str]: ...

    def voice_lines(self, voice: str, speaker: str | None) -> list[str]: ...

    def edit(self, id: str, text: str) -> None: ...

    def suggest(self, old: str, new: str, replace: Mapping[str, str]) -> list[tuple[str, str]]:
        """Dictionary replacements that an edit implies, without the ones in `replace`."""
        ...

    def fix(self, replace: Mapping[str, str]) -> int:
        """Applies new replacements to the lines that have no hand edit. Gives the number of changed lines."""
        ...

    def run(self, id: str) -> list[str]:
        """The ids of the same speaker's lines next to `id` on its channel."""
        ...

    def add_note(self, after: str, text: str) -> Note: ...

    def move_note(self, annotation: Note | Bookmark, after: str | None) -> Note | Bookmark:
        """`after` None puts the note before the first line."""
        ...

    def delete_line(self, id: str) -> Deleted: ...

    def delete_note(self, annotation: Note | Bookmark) -> Deleted: ...

    def undo(self, change: Deleted | Labelled) -> None: ...


class Progress(Protocol):
    @property
    def done(self) -> int: ...

    @property
    def total(self) -> int:
        """Bytes to download. 0 until the download knows."""
        ...


class Download(Protocol):
    def progress(self) -> Iterator[Progress]:
        """Runs on a worker thread. Ends when the model is on disk or after `cancel`. Raises RuntimeError on a
        failure.
        """
        ...

    def cancel(self) -> None: ...


class Models(Protocol):
    @property
    def current(self) -> str:
        """The model in the config."""
        ...

    def ready(self) -> bool:
        """The model in the config is on disk."""
        ...

    def options(self) -> list[AsrModel]: ...

    def use(self, repo: str) -> None:
        """Saves the model to the config."""
        ...

    def download(self, repo: str) -> Download: ...

    def delete(self, repo: str) -> int:
        """Deletes a model that is not in use from the disk. Returns the bytes freed."""
        ...


class Editor(Protocol):
    """The settings, dictionary and prompt screens (P14). A saved config is used from the next session."""

    def load(self) -> Config:
        """Reads the config file again. Raises FormatError."""
        ...

    def save(self, settings: Config) -> None:
        """Checks and writes the config, with a backup. Raises FormatError."""
        ...

    def templates(self, settings: Config) -> list[str]: ...

    def config_folder(self) -> Path:
        """A relative path in the config starts here."""
        ...

    def themes(self) -> tuple[dict[str, Palette], dict[str, FormatError]]:
        """Reads the theme files again. Gives each theme that works, and the error of each file that does not."""
        ...

    def template_list(self, settings: Config) -> list[tuple[str, bool]]:
        """Each template name, and True for a template in the templates folder."""
        ...

    def render_template(self, settings: Config, name: str, *, append: bool) -> str:
        """The template with a sample session. Raises ValueError with the template error."""
        ...

    def write_template(self, settings: Config, name: str, folder: str, *, append: bool) -> Path:
        """Writes the sample note to a new file in the vault folder, and returns its path in the vault. Raises
        ValueError or OSError.
        """
        ...

    def seed_templates(self, folder: str) -> tuple[Seeded, Config]:
        """Copies the templates into `folder`, and saves the config that uses it. Raises FormatError or OSError."""
        ...

    def folders(self, settings: Config) -> list[str]:
        """The folders in the vault, relative to it."""
        ...

    def found_items(self, settings: Config) -> list[str]: ...

    def mics(self) -> list[str]: ...

    def ollama_models(self, settings: Config) -> list[str]:
        """Raises RuntimeError when Ollama does not answer. Slow: call it on a worker thread."""
        ...

    def test_sentence(self, replace: Mapping[str, str], text: str) -> list[tuple[str, bool]]:
        """The text after replacement, in parts. True marks a replaced part."""
        ...

    def one_word_sources(self, replace: Mapping[str, str]) -> list[str]: ...

    def prompt_file(self, settings: Config) -> Path: ...

    def prompt(self, settings: Config) -> str: ...

    def save_prompt(self, settings: Config, text: str) -> Path | None: ...

    def preview(self, settings: Config, text: str) -> tuple[str, str] | None:
        """The session title and the filled user message, or None with no transcript."""
        ...


class Asker(Protocol):
    """Ask your notes (D57). Each slow call runs on a worker thread and raises AskError."""

    @property
    def notes(self) -> int: ...

    def check(self) -> None: ...

    def refresh(self, progress: Callable[[int, int], None]) -> int:
        """Embeds new and changed notes. `progress` can raise to stop. Returns the number of notes."""
        ...

    def search(self, question: str) -> list[Hit]: ...

    def answer(self, question: str, hits: list[Hit], on_text: Callable[[str], object], today: date) -> Answer:
        """`on_text` gets each part of the answer as it comes, and can raise to stop."""
        ...

    def open_in_obsidian(self, hit: Hit) -> None: ...


class Backend(Protocol):
    @property
    def user_name(self) -> str: ...

    @property
    def require_consent(self) -> bool: ...

    @property
    def theme(self) -> str: ...

    @property
    def mascot(self) -> MascotConfig: ...

    def live_status(self) -> Status:
        """Before a recording: "on" when the model is on disk, else "off" with a hint."""
        ...

    def start(self, mode: Mode, consent: Consent | None) -> tuple[Recording, list[str]]:
        """Returns the recording and its warnings. Raises RuntimeError when the mic does not start."""
        ...

    def wrap_up(self, path: Path) -> WrapUp: ...

    @property
    def models(self) -> Models: ...

    @property
    def editor(self) -> Editor: ...

    def doctor(self) -> list[Check]:
        """Slow: it records the mic for one second. Call it on a worker thread."""
        ...

    def sessions(self) -> list[SessionRow]:
        """Newest first."""
        ...

    def delete_audio(self, path: Path) -> int:
        """Returns the bytes freed."""
        ...

    def delete_transcript(self, path: Path) -> int: ...

    def expire_audio(self) -> Expired: ...

    def expire_transcripts(self) -> Expired: ...

    def ask(self) -> Asker: ...
