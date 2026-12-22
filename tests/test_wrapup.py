import os
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from smolscribe import api, config, finds
from smolscribe.asr.base import VoicePart
from smolscribe.config.file import defaults_text
from smolscribe.model import Retention
from smolscribe.wrapup import Backend, Cancelled, Choices, Step, Summarised, WrapUp, Written, slug
from tests.asr.fakes import FakeTranscriber
from tests.process.test_pipeline import meeting  # noqa: F401  (fixture)

TODAY = date(2026, 12, 14)


@pytest.fixture
def settings(tmp_path: Path) -> config.Config:
    vault = tmp_path / "vault"
    text = defaults_text().replace('vault = "~/Vault"', f'vault = "{vault}"', 1)
    parsed = config.parse_config(text, "test")
    one_on_one = config.Profile("one_on_one", "1:1", "default.md.j2", "People", False, "append")
    return replace(parsed, profiles={**parsed.profiles, "one_on_one": one_on_one})


@pytest.fixture
def wrap(meeting: api.Session, settings: config.Config) -> WrapUp:  # noqa: F811
    return WrapUp(
        api.Session.open(meeting.path),
        settings,
        transcriber=FakeTranscriber,
        on_disk=lambda _: False,
        today=lambda: TODAY,
    )


def choices(**changes) -> Choices:
    base = Choices("meeting", "Release sync!", "Meetings/Inbox", None, keep_audio=False, summary=False)
    return replace(base, **changes)


def test_defaults_come_from_the_profile_and_meta(wrap: WrapUp):
    found = wrap.defaults()
    assert (found.profile, found.title, found.folder, found.note, found.keep_audio) == (
        "meeting",
        "",
        "Meetings/Inbox",
        None,
        False,
    )
    assert wrap.channels == ["mic", "system"]
    assert wrap.duration == 6.0


def test_save_writes_title_slug_profile_and_retention(wrap: WrapUp):
    wrap.save(choices())
    meta = wrap.session.read_meta()
    assert (meta.session.title, meta.session.slug, meta.session.profile) == ("Release sync!", "release-sync", "meeting")
    assert meta.retention is not None and meta.retention.delete_after == date(2026, 12, 21)
    assert not meta.retention.keep_audio

    wrap.save(choices(keep_audio=True, title=""))
    meta = wrap.session.read_meta()
    assert meta.retention is not None and meta.retention.keep_audio and meta.retention.delete_after is None
    assert meta.session.title is None and meta.session.slug is None
    assert wrap.defaults().keep_audio


def test_folders_skip_hidden_ones_and_notes_are_newest_first(wrap: WrapUp, settings: config.Config):
    vault = settings.general.vault_path
    for folder in ["Meetings/Inbox", "People", ".obsidian/plugins", ".trash"]:
        (vault / folder).mkdir(parents=True)
    for age, name in enumerate(["Sam 1-1", "Priya 1-1"]):
        note = vault / "People" / f"{name}.md"
        note.write_text("x", encoding="utf-8")
        mtime = 1_000_000 - age * 100
        os.utime(note, (mtime, mtime))
    (vault / "People" / "image.png").write_bytes(b"")
    assert wrap.folders() == ["Meetings", "Meetings/Inbox", "People"]
    assert wrap.notes("People") == ["Sam 1-1", "Priya 1-1"]
    assert wrap.notes("Missing") == []


def process(wrap: WrapUp, chosen: Choices, progress: Callable[[Step, float], None]) -> Written:
    wrap.transcribe(chosen, progress)
    summarised = wrap.summarise(chosen, progress)
    if summarised.title is not None:
        chosen = replace(chosen, title=summarised.title)
    return wrap.write(chosen, progress, summarised)


def test_process_reports_each_channel_and_writes_a_new_note(wrap: WrapUp, settings: config.Config):
    seen: list[tuple[str, float]] = []
    written = process(wrap, choices(folder="Meetings/Planning"), lambda step, f: seen.append((step, f)))
    assert written.path == settings.general.vault_path / "Meetings/Planning" / "2026-12-13 Release sync!.md"
    assert written.path.read_text(encoding="utf-8").startswith("---")
    assert seen == [("mic", 0.0), ("mic", 1.0), ("system", 0.0), ("system", 1.0), ("write", 0.0), ("write", 1.0)]
    assert wrap.session.transcript_path.is_file()


def test_process_appends_to_a_running_note(wrap: WrapUp, settings: config.Config):
    written = process(wrap, choices(profile="one_on_one", folder="People", note="Sam 1-1"), lambda *_: None)
    assert written.path == settings.general.vault_path / "People" / "Sam 1-1.md"
    again = process(wrap, choices(profile="one_on_one", folder="People", note="Sam 1-1"), lambda *_: None)
    assert again.path == written.path
    assert written.path.read_text(encoding="utf-8").count("## 2026-12-13") == 2


def test_cancel_stops_before_the_transcript_and_the_vault(wrap: WrapUp, settings: config.Config):
    def progress(step: str, fraction: float) -> None:
        if step == "system":
            raise Cancelled

    with pytest.raises(Cancelled):
        process(wrap, choices(), progress)
    assert not wrap.session.transcript_path.exists()
    assert not settings.general.vault_path.exists()


def test_a_written_note_can_give_an_item_but_a_failed_write_gives_none(
    wrap: WrapUp, settings: config.Config, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(finds, "ONE_SESSION_IN", 1)
    wrap.transcribe(choices(), lambda *_: None)
    vault = settings.general.vault_path
    vault.write_text("not a folder", encoding="utf-8")
    assert wrap.write(choices(), lambda *_: None).item is None
    vault.unlink()
    written = wrap.write(choices(), lambda *_: None)
    assert written.item is not None
    assert finds.found_items(wrap.path.parent) == [written.item]


def test_a_writer_error_keeps_the_note_in_the_session_folder(wrap: WrapUp, settings: config.Config):
    settings.general.vault_path.parent.mkdir(parents=True, exist_ok=True)
    settings.general.vault_path.write_text("not a folder", encoding="utf-8")
    written = process(wrap, choices(), lambda *_: None)
    assert written.path is None and written.error
    assert written.fallback == wrap.session.note_path and written.fallback.read_text(encoding="utf-8")


def test_a_cancelled_rerun_keeps_the_reviewed_transcript(wrap: WrapUp):
    process(wrap, choices(), lambda *_: None)
    wrap.review().label(["u0001"], "Sam")
    reviewed = wrap.session.transcript_path.read_bytes()

    def progress(step: str, fraction: float) -> None:
        if step == "system":
            raise Cancelled

    with pytest.raises(Cancelled):
        wrap.transcribe(choices(), progress)
    assert wrap.session.transcript_path.read_bytes() == reviewed
    assert wrap.session.previous_transcript_path.read_bytes() == reviewed


def test_slug():
    assert slug("  Release sync! 2  ") == "release-sync-2"


class FakeSummariser:
    model = "fake"
    num_ctx = 32768

    def __init__(self, error: str | None = None, labels: str = '{"title": "Ship on Thursday", "tags": ["release"]}'):
        self.error = error
        self.labels = labels

    def summarise(self, prompt, on_text=None) -> api.Summary:
        if on_text is not None:
            on_text("We agreed")
        if self.error:
            raise api.SummaryError(self.error)
        return api.Summary("We agreed to ship on Thursday.")

    def complete_json(self, prompt, schema) -> str:
        return self.labels


def test_the_summary_row_needs_an_ollama_model(wrap: WrapUp, settings: config.Config):
    assert not wrap.summary_ready
    llm = replace(settings.llm, enabled=True, model="qwen2.5:14b")
    assert WrapUp(wrap.session, replace(settings, llm=llm)).summary_ready


def test_process_adds_the_summary_to_the_note(meeting: api.Session, settings: config.Config):  # noqa: F811
    wrap = WrapUp(meeting, settings, transcriber=FakeTranscriber, summariser=FakeSummariser())
    seen: list[tuple[str, float]] = []
    written = process(wrap, choices(summary=True), lambda step, f: seen.append((step, f)))
    assert written.path is not None and written.summary_error is None
    assert "We agreed to ship on Thursday." in written.path.read_text(encoding="utf-8")
    assert [s for s in seen if s[0] == "summary"] == [("summary", 0.0), ("summary", 0.5), ("summary", 1.0)]
    assert written.tags == ("release",)
    assert written.path.name == "2026-12-13 Release sync!.md"


def test_an_untitled_session_takes_the_suggested_title(meeting: api.Session, settings: config.Config):  # noqa: F811
    wrap = WrapUp(meeting, settings, transcriber=FakeTranscriber, summariser=FakeSummariser())
    written = process(wrap, choices(title="", summary=True), lambda *_: None)
    assert written.path is not None and written.path.name == "2026-12-13 Ship on Thursday.md"
    note = written.path.read_text(encoding="utf-8")
    assert note.startswith('---\ntitle: "Ship on Thursday"\n')
    assert 'tags: ["release"]\n' in note
    assert wrap.session.read_meta().session.title == "Ship on Thursday"


def test_summarise_suggests_a_title_only_when_none_was_typed(meeting: api.Session, settings: config.Config):  # noqa: F811
    wrap = WrapUp(meeting, settings, transcriber=FakeTranscriber, summariser=FakeSummariser())
    wrap.transcribe(choices(title=""), lambda *_: None)
    assert wrap.summarise(choices(title="", summary=True), lambda *_: None).title == "Ship on Thursday"
    assert wrap.summarise(choices(summary=True), lambda *_: None).title is None
    assert wrap.summarise(choices(title=""), lambda *_: None) == Summarised()


def test_write_saves_the_confirmed_title(wrap: WrapUp):
    wrap.transcribe(choices(title=""), lambda *_: None)
    written = wrap.write(choices(title="Edited title"), lambda *_: None, Summarised(title="Edited title"))
    assert written.path is not None and written.path.name == "2026-12-13 Edited title.md"
    assert (wrap.session.read_meta().session.title, wrap.session.read_meta().session.slug) == (
        "Edited title",
        "edited-title",
    )


def test_a_failed_title_and_tags_call_still_writes_the_note(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    wrap = WrapUp(meeting, settings, transcriber=FakeTranscriber, summariser=FakeSummariser(labels="[]"))
    written = process(wrap, choices(summary=True), lambda *_: None)
    assert written.path is not None and written.summary_error is None
    assert written.labels_error is not None and "not a JSON object" in written.labels_error
    assert written.tags == ()


def test_title_and_tags_off_makes_no_labels(meeting: api.Session, settings: config.Config):  # noqa: F811
    off = replace(settings, llm=replace(settings.llm, title_and_tags=False))
    wrap = WrapUp(meeting, off, transcriber=FakeTranscriber, summariser=FakeSummariser())
    written = process(wrap, choices(summary=True), lambda *_: None)
    assert written.tags == () and written.labels_error is None
    assert not wrap.session.labels_path.exists()


def test_a_failed_summary_still_writes_the_note(meeting: api.Session, settings: config.Config):  # noqa: F811
    wrap = WrapUp(meeting, settings, transcriber=FakeTranscriber, summariser=FakeSummariser("Ollama is not running"))
    written = process(wrap, choices(summary=True), lambda *_: None)
    assert written.path is not None and written.path.is_file()
    assert written.summary_error == "Ollama is not running"


def test_an_unfinished_session_takes_its_duration_from_the_audio(wrap: WrapUp):
    meta = wrap.session.read_meta()
    wrap.session.write_meta(replace(meta, session=replace(meta.session, ended_at=None, duration_s=None)))
    assert wrap.duration == 6.0


def test_the_backend_lists_and_expires_the_sessions_in_sessions_dir(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    meta = meeting.read_meta()
    meeting.write_meta(replace(meta, retention=Retention(keep_audio=False, delete_after=date(2000, 1, 1))))
    general = replace(settings.general, sessions_dir=str(meeting.path.parent))
    backend = Backend(settings=replace(settings, general=general))
    assert [r.state for r in backend.sessions()] == ["unprocessed"]
    assert backend.expire_audio() == (0, 0)

    meeting.write_transcript([])
    size = meeting.mic_wav.stat().st_size + meeting.system_wav.stat().st_size
    assert backend.expire_audio() == (1, size)
    assert [(r.state, r.audio_deleted) for r in backend.sessions()] == [("transcribed", True)]


def test_a_written_note_starts_the_transcript_retention(wrap: WrapUp, settings: config.Config):
    process(wrap, choices(), lambda *_: None)
    retention = wrap.session.read_meta().retention
    assert retention is not None and retention.note_written_at is not None
    general = replace(settings.general, sessions_dir=str(wrap.session.path.parent), transcript_retention_days=1)
    backend = Backend(settings=replace(settings, general=general))
    assert backend.expire_transcripts() == (0, 0)

    old = replace(retention, note_written_at=retention.note_written_at.replace(year=2000))
    wrap.session.write_meta(replace(wrap.session.read_meta(), retention=old))
    assert backend.expire_transcripts().sessions == 1
    assert [r.state for r in backend.sessions()] == ["scrubbed"]


def test_a_failed_write_does_not_start_the_transcript_retention(wrap: WrapUp, settings: config.Config):
    settings.general.vault_path.parent.mkdir(parents=True, exist_ok=True)
    settings.general.vault_path.write_text("not a folder", encoding="utf-8")
    process(wrap, choices(), lambda *_: None)
    retention = wrap.session.read_meta().retention
    assert retention is not None and retention.note_written_at is None


def test_save_keeps_the_deleted_times(wrap: WrapUp):
    wrap.save(choices())
    meta = wrap.session.read_meta()
    assert meta.retention is not None
    deleted = replace(meta.retention, audio_deleted_at=meta.session.created)
    wrap.session.write_meta(replace(meta, retention=deleted))
    wrap.save(choices(keep_audio=True))
    retention = wrap.session.read_meta().retention
    assert retention is not None and retention.audio_deleted_at == meta.session.created


def test_notes_fill_the_folder_placeholders_with_the_saved_title(wrap: WrapUp, settings: config.Config):
    wrap.save(choices(title="Sam"))
    created = wrap.session.read_meta().session.created
    folder = settings.general.vault_path / "People" / f"{created:%Y}" / "sam"
    folder.mkdir(parents=True)
    (folder / "Sam 1-1.md").write_text("x", encoding="utf-8")
    assert wrap.notes("People/{{ year }}/{{ slug }}") == ["Sam 1-1"]


def test_a_root_or_empty_profile_folder_uses_the_default_folder(meeting: api.Session, settings: config.Config):  # noqa: F811
    profiles = {name: replace(p, folder="/") for name, p in settings.profiles.items()}
    general = replace(settings.general, default_folder="Transcriptions/")
    wrap = WrapUp(api.Session.open(meeting.path), replace(settings, general=general, profiles=profiles))
    assert wrap.defaults().folder == "Transcriptions"


class FakeSplitter:
    def __init__(self) -> None:
        self.calls = 0

    def split(self, audio, people, progress=None) -> list[VoicePart]:
        self.calls += 1
        if progress is not None:
            progress(0.5)
        return [VoicePart(0.0, 60.0, 0)]


def test_the_voice_split_runs_after_the_transcript_and_a_rerun_reuses_it(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    splitter = FakeSplitter()
    wrap = WrapUp(
        api.Session.open(meeting.path),
        settings,
        transcriber=FakeTranscriber,
        splitter=lambda: splitter,
        today=lambda: TODAY,
    )
    assert wrap.voices
    seen: list[tuple[str, float]] = []
    wrap.transcribe(choices(), lambda step, f: seen.append((step, f)))
    assert seen[-2:] == [("voices", 0.5), ("voices", 1.0)]
    assert {u.voice for u in wrap.session.read_transcript() if u.channel == "system"} == {"A"}
    assert {u.voice for u in wrap.session.read_transcript() if u.channel == "mic"} == {None}
    wrap.transcribe(choices(), lambda *_: None)
    assert splitter.calls == 1


def test_no_voice_step_without_the_model(wrap: WrapUp):
    assert not wrap.voices


def test_no_voice_step_when_voices_is_off(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    off = replace(settings, asr=replace(settings.asr, voices=False))
    wrap = WrapUp(api.Session.open(meeting.path), off, transcriber=FakeTranscriber, splitter=FakeSplitter)
    assert not wrap.voices


def test_marks_with_one_person_skip_the_voice_split(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    with meeting.events_path.open("a") as log:
        log.write('{"t": 1.0, "type": "speaker_mark", "speaker": "Sam", "channel": "system"}\n')
    splitter = FakeSplitter()
    wrap = WrapUp(
        api.Session.open(meeting.path),
        settings,
        transcriber=FakeTranscriber,
        splitter=lambda: splitter,
        today=lambda: TODAY,
    )
    assert wrap.voices and not wrap.defaults().voices
    wrap.transcribe(choices(voices=True), lambda *_: None)
    assert splitter.calls == 0


def test_voices_off_in_the_choices_skips_the_split(
    meeting: api.Session,  # noqa: F811
    settings: config.Config,
):
    splitter = FakeSplitter()
    wrap = WrapUp(
        api.Session.open(meeting.path),
        settings,
        transcriber=FakeTranscriber,
        splitter=lambda: splitter,
        today=lambda: TODAY,
    )
    wrap.transcribe(choices(voices=False), lambda *_: None)
    assert splitter.calls == 0
    assert {u.voice for u in wrap.session.read_transcript()} == {None}
