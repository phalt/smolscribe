from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from smolscribe.model import Asr, Capture, Consent, Meta, Retention, SessionInfo
from smolscribe.store.fields import FormatError
from smolscribe.store.meta import meta_to_toml, parse_meta

BST = timezone(timedelta(hours=1))
CONSENT = Consent(
    confirmed_at=datetime(2026, 7, 1, 13, 59, 20, tzinfo=BST), participants_consent=True, self_confirmed=True
)
MINIMAL = Meta(
    session=SessionInfo(id="2026-07-01_140000", created=datetime(2026, 7, 1, 14, 0, tzinfo=BST)), consent=CONSENT
)
FULL = Meta(
    session=SessionInfo(
        id="2026-07-01_140000",
        created=datetime(2026, 7, 1, 14, 0, tzinfo=BST),
        title='Sprint "planning"',
        slug="sprint-planning",
        profile="planning",
        ended_at=datetime(2026, 7, 1, 15, 0, 12, 400000, tzinfo=BST),
        duration_s=3612.4,
    ),
    consent=CONSENT,
    capture=Capture(
        mic_device="MacBook Pro Microphone",
        system_source="coreaudio-tap",
        mic_offset_s=0.0,
        system_offset_s=0.042,
        system_missing=True,
    ),
    asr=Asr(
        backend="parakeet-mlx", model="parakeet-tdt-0.6b-v3", processed_at=datetime(2026, 7, 1, 15, 10, tzinfo=BST)
    ),
    retention=Retention(
        keep_audio=False,
        delete_after=date(2026, 7, 8),
        audio_deleted_at=datetime(2026, 7, 8, 9, 0, tzinfo=BST),
        note_written_at=datetime(2026, 7, 1, 15, 12, tzinfo=BST),
        transcript_deleted_at=datetime(2026, 7, 31, 9, 0, tzinfo=BST),
    ),
)


@pytest.mark.parametrize("meta", [MINIMAL, FULL], ids=["minimal", "full"])
def test_meta_round_trips(meta: Meta):
    assert parse_meta(meta_to_toml(meta), "meta.toml") == meta


def test_minimal_meta_leaves_out_unset_fields_and_tables():
    assert meta_to_toml(MINIMAL) == (
        "[session]\n"
        'id = "2026-07-01_140000"\n'
        "created = 2026-07-01T14:00:00+01:00\n"
        "\n"
        "[consent]\n"
        "confirmed_at = 2026-07-01T13:59:20+01:00\n"
        "participants_consent = true\n"
        "self_confirmed = true\n"
    )


def test_local_offsets_survive_the_round_trip():
    created = parse_meta(meta_to_toml(MINIMAL), "meta.toml").session.created
    assert created.utcoffset() == timedelta(hours=1)


def test_unfinished_means_no_ended_at():
    assert MINIMAL.unfinished
    assert not FULL.unfinished


def test_system_missing_defaults_to_false():
    meta = parse_meta(meta_to_toml(MINIMAL) + '\n[capture]\nmic_device = "Mic"\n', "meta.toml")
    assert meta.capture == Capture(mic_device="Mic")


def toml_with(extra: str, session: str = "created = 2026-07-01T14:00:00+01:00") -> str:
    return (
        f'[session]\nid = "2026-07-01_140000"\n{session}\n\n'
        "[consent]\nconfirmed_at = 2026-07-01T13:59:20Z\nparticipants_consent = true\nself_confirmed = true\n"
        f"{extra}"
    )


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (toml_with("", session="created = 2026-07-01T14:00:00"), r"meta.toml \[session\]: 'created' must carry a UTC"),
        (toml_with("", session='created = "2026-07-01"'), r"'created' must be a date and time, got str"),
        (toml_with("", session=""), r"'created' is missing"),
        (toml_with("\n[retention]\nkeep_audio = true\ndelete_after = 2026-07-08T00:00:00Z\n"), r"must be a date, got"),
        (toml_with("\n[retention]\nkeep_audio = 1\n"), r"'keep_audio' must be true or false, got int"),
        (toml_with("\n[extra]\nx = 1\n"), r"meta.toml: unknown keys: extra"),
        (toml_with("", session="created = 2026-07-01T14:00:00Z\nsummary = true"), r"unknown keys: summary"),
        (toml_with("\n[asr]\nbackend = 'x'\n"), r"\[asr\]: 'model' is missing"),
        ("[session\n", r"meta.toml: not valid TOML"),
        ("[consent]\nconfirmed_at = 2026-07-01T14:00:00Z\n", r"meta.toml: 'session' is missing"),
    ],
)
def test_a_wrong_meta_fails_with_the_reason(content: str, message: str):
    with pytest.raises(FormatError, match=message):
        parse_meta(content, "meta.toml")


def test_utc_written_as_z_reads_back_with_a_zero_offset():
    meta = parse_meta(toml_with(""), "meta.toml")
    assert meta.consent is not None
    assert meta.consent.confirmed_at == datetime(2026, 7, 1, 13, 59, 20, tzinfo=UTC)


def test_a_solo_voice_note_has_no_consent_table(started):
    meta = Meta(session=SessionInfo(id="2026-12-13_140005", created=started))
    text = meta_to_toml(meta)
    assert "[consent]" not in text
    assert parse_meta(text, "meta.toml") == meta
