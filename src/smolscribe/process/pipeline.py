"""The process stage: each channel WAV to `transcript.jsonl` (handoff §4, D4)."""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from smolscribe.asr.audio import load_16k, wav_seconds
from smolscribe.asr.base import Transcriber
from smolscribe.asr.dictionary import Dictionary
from smolscribe.model import CHANNELS, Asr, Capture, Channel, Utterance
from smolscribe.store.session import Session

DIGITS = 3


class NoAudioError(RuntimeError):
    pass


def channel_wavs(session: Session) -> dict[Channel, Path]:
    """A voice note (D21) or a session without the tap has no `system.wav`."""
    paths: dict[Channel, Path] = {"mic": session.mic_wav, "system": session.system_wav}
    return {channel: paths[channel] for channel in CHANNELS if paths[channel].is_file()}


def keep_reviewed_transcript(session: Session) -> Path | None:
    """A new ASR run gives new utterances, so review labels and edits cannot carry over (D27). Moves a reviewed
    transcript to `transcript.prev.jsonl` and returns that path.
    """
    if not session.transcript_path.is_file():
        return None
    if not any(u.edited or u.speaker is not None for u in session.read_transcript()):
        return None
    session.transcript_path.replace(session.previous_transcript_path)
    return session.previous_transcript_path


def transcribe_session(
    session: Session,
    transcriber: Transcriber,
    dictionary: Dictionary,
    now: datetime,
    progress: Callable[[Channel, float], None] | None = None,
) -> list[Utterance]:
    """Replaces `transcript.jsonl`. The same audio and model give the same file on each run. `progress` gets each
    channel's done fraction, and can raise to stop before the transcript changes.

    Times are session time: each WAV starts at its capture offset. The mic trails the tap by about 77 ms, and
    v1 does not correct that (P1).
    """
    wavs = channel_wavs(session)
    if not wavs:
        raise NoAudioError(f"{session.path} has no mic.wav or system.wav")
    meta = session.read_meta()
    capture = meta.capture or Capture()
    offsets: dict[Channel, float] = {"mic": capture.mic_offset_s or 0.0, "system": capture.system_offset_s or 0.0}

    found: list[Utterance] = []
    for channel, wav in wavs.items():
        report = None if progress is None else _for_channel(progress, channel)
        for segment in transcriber.transcribe(load_16k(wav), report):
            if not segment.text:
                continue
            found.append(
                Utterance(
                    id="",
                    start=round(offsets[channel] + segment.start, DIGITS),
                    end=round(offsets[channel] + segment.end, DIGITS),
                    channel=channel,
                    text=dictionary.apply_text(segment.text),
                    raw=segment.text,
                )
            )
    found.sort(key=lambda u: (u.start, CHANNELS.index(u.channel)))
    utterances = [replace(u, id=f"u{number:04d}") for number, u in enumerate(found, start=1)]
    session.write_transcript(utterances)

    info = meta.session
    if info.duration_s is None:
        # An unfinished session has no duration (D6), so it comes from the audio.
        seconds = max(offsets[channel] + wav_seconds(wav) for channel, wav in wavs.items())
        info = replace(info, duration_s=round(seconds, DIGITS))
    asr = Asr(backend=transcriber.backend, model=transcriber.model, processed_at=now)
    session.write_meta(replace(meta, session=info, asr=asr))
    return utterances


def _for_channel(progress: Callable[[Channel, float], None], channel: Channel) -> Callable[[float], None]:
    return lambda fraction: progress(channel, fraction)
