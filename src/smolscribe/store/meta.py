import tomllib
from collections.abc import Callable
from typing import Any

import tomlkit

from smolscribe.model import Asr, Capture, Consent, Meta, Retention, SessionInfo
from smolscribe.store.fields import Fields, FormatError


def meta_to_toml(meta: Meta) -> str:
    s = meta.session
    tables: dict[str, dict[str, Any]] = {
        "session": {
            "id": s.id,
            "title": s.title,
            "slug": s.slug,
            "profile": s.profile,
            "created": s.created,
            "ended_at": s.ended_at,
            "duration_s": s.duration_s,
        },
    }
    if meta.consent is not None:
        tables["consent"] = {
            "confirmed_at": meta.consent.confirmed_at,
            "participants_consent": meta.consent.participants_consent,
            "self_confirmed": meta.consent.self_confirmed,
        }
    if meta.capture is not None:
        tables["capture"] = {
            "mic_device": meta.capture.mic_device,
            "system_source": meta.capture.system_source,
            "mic_offset_s": meta.capture.mic_offset_s,
            "system_offset_s": meta.capture.system_offset_s,
            "system_missing": meta.capture.system_missing,
        }
    if meta.asr is not None:
        tables["asr"] = {
            "backend": meta.asr.backend,
            "model": meta.asr.model,
            "processed_at": meta.asr.processed_at,
        }
    if meta.retention is not None:
        tables["retention"] = {
            "keep_audio": meta.retention.keep_audio,
            "delete_after": meta.retention.delete_after,
            "audio_deleted_at": meta.retention.audio_deleted_at,
            "note_written_at": meta.retention.note_written_at,
            "transcript_deleted_at": meta.retention.transcript_deleted_at,
        }
    # TOML has no null.
    without_nulls = {name: {k: v for k, v in table.items() if v is not None} for name, table in tables.items()}
    return tomlkit.dumps(without_nulls)


def parse_meta(content: str, source: str) -> Meta:
    try:
        data = tomllib.loads(content)
    except tomllib.TOMLDecodeError as error:
        raise FormatError(source, f"not valid TOML: {error}") from error
    root = Fields(data, source)
    meta = Meta(
        session=_session(root.table("session")),
        consent=_optional(root.opt_table("consent"), _consent),
        capture=_optional(root.opt_table("capture"), _capture),
        asr=_optional(root.opt_table("asr"), _asr),
        retention=_optional(root.opt_table("retention"), _retention),
    )
    root.done()
    return meta


def _optional[T](fields: Fields | None, parse: Callable[[Fields], T]) -> T | None:
    return None if fields is None else parse(fields)


def _session(f: Fields) -> SessionInfo:
    value = SessionInfo(
        id=f.text("id"),
        title=f.opt_text("title"),
        slug=f.opt_text("slug"),
        profile=f.opt_text("profile"),
        created=f.timestamp("created"),
        ended_at=f.opt_timestamp("ended_at"),
        duration_s=f.opt_number("duration_s", non_negative=True),
    )
    f.done()
    return value


def _consent(f: Fields) -> Consent:
    value = Consent(
        confirmed_at=f.timestamp("confirmed_at"),
        participants_consent=f.flag("participants_consent"),
        self_confirmed=f.flag("self_confirmed"),
    )
    f.done()
    return value


def _capture(f: Fields) -> Capture:
    value = Capture(
        mic_device=f.opt_text("mic_device"),
        system_source=f.opt_text("system_source"),
        mic_offset_s=f.opt_number("mic_offset_s"),
        system_offset_s=f.opt_number("system_offset_s"),
        system_missing=f.flag("system_missing", default=False),
    )
    f.done()
    return value


def _asr(f: Fields) -> Asr:
    value = Asr(backend=f.text("backend"), model=f.text("model"), processed_at=f.timestamp("processed_at"))
    f.done()
    return value


def _retention(f: Fields) -> Retention:
    value = Retention(
        keep_audio=f.flag("keep_audio"),
        delete_after=f.opt_day("delete_after"),
        audio_deleted_at=f.opt_timestamp("audio_deleted_at"),
        note_written_at=f.opt_timestamp("note_written_at"),
        transcript_deleted_at=f.opt_timestamp("transcript_deleted_at"),
    )
    f.done()
    return value
