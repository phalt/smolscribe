from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime

from smolscribe.capture.base import AudioSource, Listener, SourceInfo
from smolscribe.capture.clock import SessionClock
from smolscribe.capture.track import Track
from smolscribe.model import Bookmark, Capture, Channel, Event, Mute, Note, Pause, SpeakerMark
from smolscribe.store.session import EventLog, Session

SILENCE_WARNING_S = 10.0
PERMISSION_HINT = (
    "This is correct if no call or video is playing. If one is playing, your terminal app needs the System Audio "
    "Recording permission: System Settings, Privacy & Security, Screen & System Audio Recording, System Audio "
    "Recording Only. Then quit and reopen the terminal."
)


class RecordError(RuntimeError):
    pass


@dataclass(frozen=True)
class NamedSource:
    name: str
    source: AudioSource


class Recorder:
    """Call `check` about once a second."""

    def __init__(
        self,
        session: Session,
        sources: Mapping[Channel, NamedSource],
        listeners: Mapping[Channel, Listener] | None = None,
    ) -> None:
        """Each listener gets a copy of its channel's audio, for the live text (D24)."""
        self.session = session
        self._listeners = listeners or {}
        self.paused = False
        self.muted = False
        self._sources = sources
        self._clock = SessionClock()
        self._tracks: dict[Channel, Track] = {}
        self._infos: dict[Channel, SourceInfo] = {}
        self._log: EventLog | None = None
        self._system_missing = False
        self._offsets_saved = False
        self._warned_silence = False
        self._stopped = False

    def start(self) -> list[str]:
        """Returns warnings."""
        self._clock = SessionClock()
        self._log = self.session.event_log()
        warnings = []
        for channel, named in self._sources.items():
            source = named.source
            track = Track(self.session.path / f"{channel}.wav", self._clock, self._listeners.get(channel))
            try:
                info = source.start(track.sink)
            except Exception as error:
                self._channel_failed(channel, error, warnings)
                continue
            try:
                track.begin(info)
            except Exception as error:
                source.stop()
                self._channel_failed(channel, error, warnings)
                continue
            self._tracks[channel] = track
            self._infos[channel] = info
            if info.warning is not None:
                warnings.append(info.warning)
        self._save_capture()
        return warnings

    def _channel_failed(self, channel: Channel, error: Exception, warnings: list[str]) -> None:
        if channel == "mic":
            self.stop()
            raise RecordError(f"The microphone did not start: {error}") from error
        self._system_missing = True
        warnings.append(f"System audio did not start: {error}. Recording the microphone only.")

    def elapsed(self) -> float:
        return self._clock.now()

    def note(self, text: str) -> Note:
        return self._append(Note(t=self._clock.now(), text=text))

    def bookmark(self, label: str) -> Bookmark:
        return self._append(Bookmark(t=self._clock.now(), label=label))

    def speaker(self, name: str, channel: Channel = "system") -> SpeakerMark:
        return self._append(SpeakerMark(t=self._clock.now(), speaker=name, channel=channel))

    def pause(self) -> Pause | None:
        """None when the recording is paused already."""
        if self.paused:
            return None
        self._set_paused(True)
        return self._append(Pause(t=self._clock.now(), action="start"))

    def resume(self) -> Pause | None:
        if not self.paused:
            return None
        event = self._append(Pause(t=self._clock.now(), action="end"))
        self._set_paused(False)
        return event

    def mute(self) -> Mute | None:
        """None when the mic is muted already. A pause does not change the mute."""
        if self.muted:
            return None
        self.muted = True
        self._silence()
        return self._append(Mute(t=self._clock.now(), action="start"))

    def unmute(self) -> Mute | None:
        if not self.muted:
            return None
        event = self._append(Mute(t=self._clock.now(), action="end"))
        self.muted = False
        self._silence()
        return event

    def check(self) -> list[str]:
        """Raises RecordError when a WAV cannot be written. Returns new warnings."""
        for channel, track in self._tracks.items():
            if track.error is not None:
                raise RecordError(f"Cannot write {channel}.wav: {track.error}") from track.error
        if not self._offsets_saved and all(t.first_sample_s is not None for t in self._tracks.values()):
            self._save_capture()
            self._offsets_saved = True
        system = self._tracks.get("system")
        if system is None or system.heard_sound or self._warned_silence:
            return []
        if system.live_bytes < SILENCE_WARNING_S * self._infos["system"].sample_rate * 2:
            return []
        self._warned_silence = True
        return [f"No system audio for {SILENCE_WARNING_S:.0f} seconds. {PERMISSION_HINT}"]

    @property
    def system_heard_sound(self) -> bool | None:
        """None when there is no system track."""
        system = self._tracks.get("system")
        return None if system is None else system.heard_sound

    def stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        errors: list[str] = []
        for channel in self._tracks:
            try:
                self._sources[channel].source.stop()
            except Exception as error:
                errors.append(f"{channel} source did not stop: {error}")
        for channel, track in self._tracks.items():
            track.close()
            if track.error is not None:
                errors.append(f"cannot write {channel}.wav: {track.error}")
        if self._log is not None:
            self._log.close()
        duration = round(self._clock.now(), 3)
        self._save_capture()
        meta = self.session.read_meta()
        ended = replace(meta.session, ended_at=datetime.now().astimezone(), duration_s=duration)
        self.session.write_meta(replace(meta, session=ended))
        if errors:
            raise RecordError("; ".join(errors))

    def _set_paused(self, paused: bool) -> None:
        self.paused = paused
        self._silence()

    def _silence(self) -> None:
        for channel, track in self._tracks.items():
            track.paused = self.paused or (self.muted and channel == "mic")

    def _append[E: Event](self, event: E) -> E:
        if self._log is None:
            raise RecordError("The recorder has not started")
        self._log.append(event)
        return event

    def _save_capture(self) -> None:
        mic, system = self._tracks.get("mic"), self._tracks.get("system")
        capture = Capture(
            mic_device=self._infos["mic"].device if "mic" in self._infos else None,
            system_source=self._sources["system"].name if "system" in self._sources else None,
            mic_offset_s=_offset(mic),
            system_offset_s=_offset(system),
            system_missing=self._system_missing,
        )
        meta = self.session.read_meta()
        self.session.write_meta(replace(meta, capture=capture))


def _offset(track: Track | None) -> float | None:
    if track is None or track.first_sample_s is None:
        return None
    return round(track.first_sample_s, 4)
