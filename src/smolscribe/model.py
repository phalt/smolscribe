"""Domain types for one recording session.

These are plain frozen dataclasses with no I/O. The parsers in `smolscribe.store` turn files into these types
and back. Field names match the file formats in `docs/session-files.md`.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

Channel = Literal["mic", "system"]
CHANNELS: tuple[Channel, ...] = ("mic", "system")

PauseAction = Literal["start", "end"]
PAUSE_ACTIONS: tuple[PauseAction, ...] = ("start", "end")


@dataclass(frozen=True)
class Note:
    """A note the user typed while recording. `t` is seconds from session start."""

    t: float
    text: str


@dataclass(frozen=True)
class Bookmark:
    """A marked moment, with a short label."""

    t: float
    label: str


@dataclass(frozen=True)
class SpeakerMark:
    """The user says who is speaking on a channel from this moment."""

    t: float
    speaker: str
    channel: Channel


@dataclass(frozen=True)
class Pause:
    """Start or end of an off-the-record pause (decisions D12). Audio stops, session time keeps running."""

    t: float
    action: PauseAction


Event = Note | Bookmark | SpeakerMark | Pause


@dataclass(frozen=True)
class Utterance:
    """One transcribed segment on one channel.

    `raw` is the text before dictionary replacement. `speaker` is None until labelled in review.
    """

    id: str
    start: float
    end: float
    channel: Channel
    text: str
    raw: str
    speaker: str | None = None
    edited: bool = False


@dataclass(frozen=True)
class SessionInfo:
    """The `[session]` table of `meta.toml`.

    `id` is the folder name and never changes (D15). Title, slug and profile come from the wizard after stop.
    A session with no `ended_at` is unfinished (D6).
    """

    id: str
    created: datetime
    title: str | None = None
    slug: str | None = None
    profile: str | None = None
    ended_at: datetime | None = None
    duration_s: float | None = None


@dataclass(frozen=True)
class Consent:
    """The `[consent]` table: both consent answers and when the user gave them."""

    confirmed_at: datetime
    participants_consent: bool
    self_confirmed: bool


@dataclass(frozen=True)
class Capture:
    """The `[capture]` table: sources and each stream's first-sample offset from session start."""

    mic_device: str | None = None
    system_source: str | None = None
    mic_offset_s: float | None = None
    system_offset_s: float | None = None
    system_missing: bool = False


@dataclass(frozen=True)
class Asr:
    """The `[asr]` table: which backend and model made `transcript.jsonl`."""

    backend: str
    model: str
    processed_at: datetime


@dataclass(frozen=True)
class Retention:
    """The `[retention]` table: whether to keep the audio, and until when."""

    keep_audio: bool
    delete_after: date | None = None


@dataclass(frozen=True)
class Meta:
    """All of `meta.toml`. Stages fill in the optional tables as the session moves through the pipeline."""

    session: SessionInfo
    consent: Consent
    capture: Capture | None = None
    asr: Asr | None = None
    retention: Retention | None = None

    @property
    def unfinished(self) -> bool:
        """True when recording never reached stop (D6)."""
        return self.session.ended_at is None
