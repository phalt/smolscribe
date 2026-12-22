"""A recording with live text: the P5 recorder, the live engine (D24), and the settings that start them."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from smolscribe import config, doctor
from smolscribe.asr.base import open_transcriber
from smolscribe.asr.cache import model_on_disk
from smolscribe.asr.catalog import model_name
from smolscribe.asr.live import LiveBackend, LiveTranscriber, StreamingTranscriber
from smolscribe.capture.base import SPEAKERS_WARNING, open_source, speakers_on
from smolscribe.capture.recorder import NamedSource, Recorder, RecordError
from smolscribe.model import Bookmark, Channel, Check, Consent, LiveLine, Mute, Note, Pause, SpeakerMark
from smolscribe.modelsetup import ModelSetup
from smolscribe.platform import default_sources
from smolscribe.process.live import NO_MODEL, ChannelFeed, EngineState, LiveEngine
from smolscribe.store.fields import FormatError
from smolscribe.store.session import Session, list_sessions

Sources = Callable[[bool], Mapping[Channel, NamedSource]]
"""Takes `voice_note` and gives the sources to record."""
OpenLive = Callable[[], LiveBackend]


class LiveRecording:
    def __init__(self, session: Session, recorder: Recorder, feeds: dict[Channel, ChannelFeed], engine: LiveEngine):
        self.session = session
        self.voice_note = "system" not in feeds
        self._recorder = recorder
        self._feeds = feeds
        self._engine = engine

    @property
    def path(self) -> Path:
        return self.session.path

    @property
    def paused(self) -> bool:
        return self._recorder.paused

    @property
    def muted(self) -> bool:
        return self._recorder.muted

    def elapsed(self) -> float:
        return self._recorder.elapsed()

    def levels(self) -> dict[Channel, float]:
        return {channel: feed.level for channel, feed in self._feeds.items()}

    def note(self, text: str) -> Note:
        return self._recorder.note(text)

    def bookmark(self, label: str) -> Bookmark:
        return self._recorder.bookmark(label)

    def speaker(self, name: str) -> SpeakerMark:
        return self._recorder.speaker(name)

    def recent_speakers(self) -> list[str]:
        return recent_speakers(self.session.path.parent)

    def pause(self) -> Pause:
        event = self._recorder.pause()
        if event is None:
            raise RecordError("The recording is paused already")
        return event

    def resume(self) -> Pause:
        event = self._recorder.resume()
        if event is None:
            raise RecordError("The recording is not paused")
        return event

    def mute(self) -> Mute:
        event = self._recorder.mute()
        if event is None:
            raise RecordError("The mic is muted already")
        return event

    def unmute(self) -> Mute:
        event = self._recorder.unmute()
        if event is None:
            raise RecordError("The mic is not muted")
        return event

    def check(self) -> list[str]:
        return self._recorder.check()

    def live_status(self) -> EngineState:
        return self._engine.state

    def live_lines(self) -> list[LiveLine]:
        return self._engine.lines()

    def live_drafts(self) -> dict[Channel, str]:
        return self._engine.drafts()

    def stop(self) -> None:
        """Stops the audio first, then lets the live text finish the audio it has."""
        try:
            self._recorder.stop()
        finally:
            self._engine.stop()


@dataclass
class Recordings:
    """Starts recordings with the config. This is the TUI's backend."""

    settings: config.Config = field(default_factory=config.load)
    sources: Sources | None = None
    open_live: OpenLive | None = None
    speakers_on: Callable[[], bool] | None = None
    models: ModelSetup = field(init=False)

    def __post_init__(self) -> None:
        self.models = ModelSetup(self.settings, on_change=self._use_settings)

    def _use_settings(self, settings: config.Config) -> None:
        self.settings = settings
        self.models.settings = settings

    def doctor(self) -> list[Check]:
        return doctor.run(self.settings)

    @property
    def user_name(self) -> str:
        return self.settings.general.user_name

    @property
    def require_consent(self) -> bool:
        return self.settings.general.require_consent

    @property
    def theme(self) -> str:
        return self.settings.ui.theme

    @property
    def mascot(self) -> config.MascotConfig:
        return self.settings.mascot

    def live_status(self) -> EngineState:
        """Before a recording: is the model on disk?"""
        if self.open_live is not None or model_on_disk(self.settings.asr.model):
            return EngineState("on", self._model_label)
        return EngineState("off", NO_MODEL)

    @property
    def _model_label(self) -> str:
        return model_name(self.settings.asr.model)

    def start(self, mode: str, consent: Consent | None) -> tuple[LiveRecording, list[str]]:
        """`mode` is "meeting" or "voice_note". Raises RecordError when the mic does not start. Then the session
        folder stays, with no audio.
        """
        voice_note = mode == "voice_note"
        capture = self.settings.capture
        sources = self.sources(voice_note) if self.sources else _platform_sources(voice_note, capture.mic_device)
        session = Session.create(self.settings.general.sessions_path, datetime.now().astimezone(), consent)
        feeds = {channel: ChannelFeed() for channel in sources}
        recorder = Recorder(session, sources, feeds)
        live = self.settings.live
        engine = LiveEngine(
            feeds,
            self.open_live or self._open_model,
            session.live_log,
            chunk_s=live.chunk_s,
            window_s=live.window_s,
            label=self._model_label,
        )
        warnings = recorder.start()
        if not voice_note and capture.warn_speakers and (self.speakers_on or speakers_on)():
            warnings.insert(0, SPEAKERS_WARNING)
        engine.start()
        return LiveRecording(session, recorder, feeds, engine), warnings

    def _open_model(self) -> LiveBackend:
        backend = open_transcriber(self.settings.asr.backend, self.settings.asr.model)
        if not isinstance(backend, LiveTranscriber | StreamingTranscriber):
            raise ValueError(f"the {backend.backend} backend has no live mode")
        return backend


def recent_speakers(root: Path, limit: int = 50) -> list[str]:
    """Names from speaker marks and review labels in the sessions under `root`, newest session first."""
    names: dict[str, str] = {}
    for session in reversed(list_sessions(root)):
        for name in session_speakers(session):
            names.setdefault(name.casefold(), name)
        if len(names) >= limit:
            break
    return list(names.values())[:limit]


def session_speakers(session: Session) -> list[str]:
    """Review labels, then speaker marks, each latest first. A file that does not parse gives no names."""
    found: list[str] = []
    try:
        if session.transcript_path.is_file():
            found += [u.speaker for u in reversed(session.read_transcript()) if u.speaker is not None]
        found += [e.speaker for e in reversed(session.read_events()) if isinstance(e, SpeakerMark)]
    except (OSError, FormatError):
        pass
    return found


def _platform_sources(voice_note: bool, mic_device: str) -> dict[Channel, NamedSource]:
    names = default_sources()
    if voice_note:
        del names["system"]
    return {channel: NamedSource(name, open_source(name, mic_device)) for channel, name in names.items()}
