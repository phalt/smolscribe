from pathlib import Path

from smolscribe.ask.chunks import MAX_CHARS, split_note

GOLDEN = Path(__file__).parent.parent / "render" / "golden"


def test_a_note_splits_at_headings_and_keeps_title_date_block_and_clock():
    chunks = split_note("Meetings/Nimbus.md", (GOLDEN / "default.md").read_text())
    assert [c.heading for c in chunks] == ["Summary", "Key points", "Before the transcript starts", "Transcript"]
    assert {(c.title, c.date) for c in chunks} == {("Sprint planning: Nimbus", "2026-12-13")}
    transcript = chunks[-1]
    assert (transcript.anchor, transcript.clock) == ("^t-00-15", "00:14")
    assert transcript.text.startswith("**Them** `00:14`: So for Nimbus we need to ship.")
    assert chunks[0].anchor == "Summary"
    assert "title:" not in "".join(c.text for c in chunks)


def test_a_running_note_takes_the_date_and_the_session_from_its_headings():
    chunks = split_note("Meetings/Sam.md", (GOLDEN / "running.md").read_text())
    transcript = next(c for c in chunks if c.heading.endswith("Transcript"))
    assert transcript.heading == "2026-12-13 14:00 Sprint planning: Nimbus › Transcript"
    assert (transcript.title, transcript.date) == ("Sam", "2026-12-13")


def test_long_sections_split_between_paragraphs():
    lines = "\n\n".join(f"**Paul** `00:{i:02d}`: " + "word " * 40 for i in range(20))
    chunks = split_note("n.md", f"## Transcript\n\n{lines}\n")
    assert len(chunks) > 3
    assert all(len(c.text) <= MAX_CHARS for c in chunks)
    assert chunks[1].clock == "00:04" and chunks[1].anchor == "Transcript"


def test_a_note_without_front_matter_uses_the_file_name():
    [chunk] = split_note("Voice notes/Idea.md", "Call the bank.\n")
    assert (chunk.title, chunk.date, chunk.heading, chunk.anchor) == ("Idea", "", "", "")
