from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

Channel = Literal["mic", "system"]
CHANNELS: tuple[Channel, ...] = ("mic", "system")

Toggle = Literal["start", "end"]
TOGGLES: tuple[Toggle, ...] = ("start", "end")


@dataclass(frozen=True)
class Note:
    """`t` is seconds from session start."""

    t: float
    text: str


@dataclass(frozen=True)
class Bookmark:
    t: float
    label: str


@dataclass(frozen=True)
class SpeakerMark:
    t: float
    speaker: str
    channel: Channel


@dataclass(frozen=True)
class Pause:
    """An off-the-record pause (D12). The audio stops, but session time continues."""

    t: float
    action: Toggle


@dataclass(frozen=True)
class Mute:
    """D46."""

    t: float
    action: Toggle


Event = Note | Bookmark | SpeakerMark | Pause | Mute


@dataclass(frozen=True)
class Utterance:
    """`raw` is the text before dictionary replacement. `speaker` is None until review labels it. `voice` is the
    letter of the voice that the voice split gave a call line (D54), else None.
    """

    id: str
    start: float
    end: float
    channel: Channel
    text: str
    raw: str
    speaker: str | None = None
    edited: bool = False
    voice: str | None = None


@dataclass(frozen=True)
class VoiceSpan:
    """A part of `system.wav` in one voice (D54). Times are session seconds."""

    start: float
    end: float
    voice: str


@dataclass(frozen=True)
class LiveLine:
    """A preview line from the live transcript (D24). Times are session seconds. The note never uses it."""

    channel: Channel
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class SessionInfo:
    """`id` is the folder name and never changes (D15)."""

    id: str
    created: datetime
    title: str | None = None
    slug: str | None = None
    profile: str | None = None
    ended_at: datetime | None = None
    duration_s: float | None = None


@dataclass(frozen=True)
class Labels:
    title: str | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Consent:
    confirmed_at: datetime
    participants_consent: bool
    self_confirmed: bool


@dataclass(frozen=True)
class Capture:
    """Each offset is the time of the first sample of its stream, in seconds from session start."""

    mic_device: str | None = None
    system_source: str | None = None
    mic_offset_s: float | None = None
    system_offset_s: float | None = None
    system_missing: bool = False


@dataclass(frozen=True)
class Asr:
    backend: str
    model: str
    processed_at: datetime


@dataclass(frozen=True)
class Retention:
    keep_audio: bool
    delete_after: date | None = None
    audio_deleted_at: datetime | None = None
    note_written_at: datetime | None = None
    transcript_deleted_at: datetime | None = None


@dataclass(frozen=True)
class Meta:
    session: SessionInfo
    consent: Consent | None = None
    capture: Capture | None = None
    asr: Asr | None = None
    retention: Retention | None = None

    @property
    def unfinished(self) -> bool:
        """True when the recording did not reach stop (D6)."""
        return self.session.ended_at is None


CheckStatus = Literal["ok", "warn", "fail", "info"]


@dataclass(frozen=True)
class Check:
    """One `doctor` line. Only "fail" blocks. `fix` is the step that makes the check pass."""

    name: str
    status: CheckStatus
    value: str
    fix: str = ""


MLX_FILES = ("config.json", "model.safetensors")


ModelKind = Literal["asr", "voices"]


@dataclass(frozen=True)
class AsrModel:
    """A model that the model setup screen offers (D18). `size` is the download of `files` in bytes, and of the
    files of the repos in `also`, which download and delete with it. The "voices" model splits the call channel into
    voices (D54). It is not an ASR model, so the config does not name it.
    """

    repo: str
    size: int
    languages: str
    installed: bool = False
    files: tuple[str, ...] = MLX_FILES
    kind: ModelKind = "asr"
    also: tuple[str, ...] = ()
    title: str = ""

    @property
    def name(self) -> str:
        if self.kind == "voices":
            return "Speaker voices"
        return self.title or self.repo.rsplit("/", 1)[-1]
