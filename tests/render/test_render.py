from pathlib import Path

from smolscribe.model import Meta
from smolscribe.process.merge import merge
from smolscribe.render.render import clock, note_stem, render_note
from smolscribe.store.session import Session

FIXTURE = Path(__file__).parents[1] / "fixtures" / "2026-12-13_140005"
GOLDEN = Path(__file__).parent / "golden" / "default.md"


def render_fixture() -> str:
    session = Session.open(FIXTURE)
    timeline = merge(session.read_transcript(), session.read_events(), user_name="Paul")
    return render_note(session.read_meta(), timeline, session.summary_path.read_text(encoding="utf-8"))


def test_default_template_matches_the_golden_note():
    assert render_fixture() == GOLDEN.read_text(encoding="utf-8")


def test_clock_shows_hours_only_from_one_hour():
    assert clock(52.9) == "00:52"
    assert clock(3599.0) == "59:59"
    assert clock(3723.0) == "01:02:03"


def test_note_stem_uses_the_date_and_title():
    assert note_stem(Session.open(FIXTURE).read_meta()) == "2026-12-13 Sprint planning: Kraken"


def test_key_point_links_match_callout_block_ids():
    note = render_fixture()
    for block_id in ("t-00-02", "t-00-15", "t-00-15-2", "t-01-00-05"):
        assert f"[[#^{block_id}|" in note
        assert f"\n> ^{block_id}\n" in note


def test_a_user_template_wins_over_the_shipped_one(tmp_path: Path):
    (tmp_path / "default.md.j2").write_text("{{ title }} has {{ body | length }} blocks\n", encoding="utf-8")
    session = Session.open(FIXTURE)
    timeline = merge(session.read_transcript(), session.read_events(), user_name="Paul")
    note = render_note(session.read_meta(), timeline, template_dirs=[tmp_path])
    assert note == "Sprint planning: Kraken has 9 blocks\n"


def test_without_summary_title_or_annotations_the_note_still_renders():
    session = Session.open(FIXTURE)
    meta = session.read_meta()
    untitled = type(meta)(
        session=type(meta.session)(id=meta.session.id, created=meta.session.created), consent=meta.consent
    )
    note = render_note(untitled, merge(session.read_transcript(), [], user_name="Paul"))
    assert note.startswith('---\ntitle: "2026-12-13_140005"\n')
    assert "## Summary" not in note
    assert "## Key points" not in note
    assert "duration:" not in note
    assert "**Them** `00:14`: So for Kraken we need to ship." in note


def test_a_note_with_line_breaks_stays_inside_its_callout():
    from smolscribe.model import Note
    from smolscribe.process.merge import Timeline

    meta = Session.open(FIXTURE).read_meta()
    note = render_note(meta, Timeline(before=(), entries=(Note(1.0, "first\n\nsecond"),)))
    assert "> [!note] Note at 00:01\n> first\n>\n> second\n> ^t-00-01\n" in note


def test_a_voice_note_has_no_consent_line():
    session = Session.open(FIXTURE)
    meta = session.read_meta()
    solo = Meta(session=meta.session)
    timeline = merge([u for u in session.read_transcript() if u.channel == "mic"], [], user_name="Paul")
    note = render_note(solo, timeline)
    assert "consent:" not in note
    assert "**Paul**" in note
    assert "**Them**" not in note
