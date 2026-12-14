"""What the screens need from the library. `api.Recordings` is the real one, and the tests give a fake."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from smolscribe.model import Bookmark, Channel, Consent, LiveLine, Note, Pause, SpeakerMark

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

    def elapsed(self) -> float: ...

    def levels(self) -> dict[Channel, float]:
        """From 0.0 (silence) to 1.0 (full scale), for each channel that records."""
        ...

    def note(self, text: str) -> Note: ...

    def bookmark(self, label: str) -> Bookmark: ...

    def speaker(self, name: str) -> SpeakerMark: ...

    def pause(self) -> Pause: ...

    def resume(self) -> Pause: ...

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


class Backend(Protocol):
    @property
    def user_name(self) -> str: ...

    @property
    def require_consent(self) -> bool: ...

    def live_status(self) -> Status:
        """Before a recording: "on" when the model is on disk, else "off" with a hint."""
        ...

    def start(self, mode: Mode, consent: Consent | None) -> tuple[Recording, list[str]]:
        """Returns the recording and its warnings. Raises RuntimeError when the mic does not start."""
        ...
