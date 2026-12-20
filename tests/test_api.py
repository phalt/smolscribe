import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from smolscribe import api, config
from smolscribe.config import WriteMode
from smolscribe.config.file import defaults_text
from smolscribe.model import Labels
from smolscribe.summary.base import Prompt

FIXTURE = Path(__file__).parent / "fixtures" / "2026-12-13_140005"
GOLDEN = Path(__file__).parent / "render" / "golden" / "default.md"


def paul_config(config_dir: Path) -> Path:
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.toml").write_text(defaults_text().replace('"Me"', '"Paul"', 1), encoding="utf-8")
    return config_dir


def test_render_uses_the_profile_template_and_the_config_user_name(tmp_path: Path):
    note = api.render(api.Session.open(FIXTURE), "meeting", config_dir=paul_config(tmp_path))
    assert note == GOLDEN.read_text(encoding="utf-8")


def test_render_finds_a_user_template_first(tmp_path: Path):
    templates = paul_config(tmp_path) / "templates"
    templates.mkdir()
    (templates / "default.md.j2").write_text("{{ title }}: {{ participants | join(', ') }}\n", encoding="utf-8")
    note = api.render(api.Session.open(FIXTURE), "voice_note", config_dir=tmp_path)
    assert note == "Sprint planning: Nimbus: Them, Paul, Sam, Alex\n"


def test_render_with_an_unknown_profile_fails(tmp_path: Path):
    with pytest.raises(KeyError, match="no profile 'standup'"):
        api.render(api.Session.open(FIXTURE), "standup", config_dir=tmp_path)


def test_session_create_open_and_list(tmp_path: Path, started):
    created = api.Session.create(tmp_path, started, None)
    assert isinstance(created, api.Session)
    assert api.Session.open(created.path) == created
    assert api.Session.list(tmp_path) == [created]


def test_session_list_defaults_to_the_config_sessions_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, started):
    monkeypatch.setenv("HOME", str(tmp_path))
    created = api.Session.create(tmp_path / ".local/share/smolscribe/sessions", started, None)
    assert api.Session.list() == [created]


def test_the_api_layer_renders_without_textual(tmp_path: Path):
    script = (
        "import sys, pathlib\nfrom smolscribe import api\n"
        f"note = api.render(api.Session.open(pathlib.Path({str(FIXTURE)!r})), 'meeting')\n"
        "assert note.startswith('---')\n"
        "assert 'textual' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], check=True, env={"HOME": str(tmp_path)})


def test_render_without_a_profile_uses_the_meeting_profile_for_a_session_with_consent(tmp_path: Path):
    templates = paul_config(tmp_path) / "templates"
    templates.mkdir()
    (templates / "voice.md.j2").write_text("voice\n", encoding="utf-8")
    text = (tmp_path / "config.toml").read_text(encoding="utf-8")
    text = text.replace(
        'template = "default.md.j2"\nfolder = "Voice notes"', 'template = "voice.md.j2"\nfolder = "Voice notes"'
    )
    (tmp_path / "config.toml").write_text(text, encoding="utf-8")
    session = api.Session.open(FIXTURE)
    assert api.render(session, config_dir=tmp_path) == GOLDEN.read_text(encoding="utf-8")
    assert api.render(session, "voice_note", config_dir=tmp_path) == "voice\n"


def test_render_without_a_profile_uses_the_voice_note_profile_without_consent(tmp_path: Path, started):
    from smolscribe.api import default_profile
    from smolscribe.config import load

    session = api.Session.create(tmp_path / "sessions", started, None)
    assert default_profile(session, load(tmp_path)) == "voice_note"


def settings_for(tmp_path: Path, write: WriteMode, folder: str = "1-1s"):
    from dataclasses import replace

    from smolscribe import config

    loaded = config.load(tmp_path)
    general = replace(loaded.general, vault=str(tmp_path / "vault"), user_name="Paul")
    profile = config.Profile("one_on_one", "1:1", "default.md.j2", folder, summary=False, write=write)
    return replace(loaded, general=general, profiles={"one_on_one": profile})


def test_write_a_new_note_uses_the_date_and_the_title(tmp_path: Path):
    session = api.Session.open(FIXTURE)
    settings = settings_for(tmp_path, "new", folder="")
    first = api.write(session, "one_on_one", settings=settings, config_dir=tmp_path)
    second = api.write(session, "one_on_one", settings=settings, config_dir=tmp_path)
    assert first == tmp_path / "vault" / "Meetings" / "Inbox" / "2026-12-13 Sprint planning Nimbus.md"
    assert second.name == "2026-12-13 Sprint planning Nimbus 2.md"
    assert first.read_text(encoding="utf-8") == GOLDEN.read_text(encoding="utf-8")


def test_write_to_a_running_note_creates_it_then_appends(tmp_path: Path):
    session = api.Session.open(FIXTURE)
    settings = settings_for(tmp_path, "append")
    path = api.write(session, "one_on_one", name="Sam", settings=settings, config_dir=tmp_path)
    created = path.read_text(encoding="utf-8")
    assert created == (Path(__file__).parent / "render" / "golden" / "running.md").read_text(encoding="utf-8")
    api.write(session, "one_on_one", name="Sam", settings=settings, config_dir=tmp_path)
    after = path.read_text(encoding="utf-8")
    assert after.startswith(created)
    added = after[len(created) :]
    assert added.startswith("\n## 2026-12-13 14:00 Sprint planning: Nimbus\n")
    assert "title:" not in added


def test_a_running_note_needs_a_name(tmp_path: Path):
    with pytest.raises(ValueError, match="needs a note name"):
        api.write(
            api.Session.open(FIXTURE),
            "one_on_one",
            settings=settings_for(tmp_path, "append"),
            config_dir=tmp_path,
        )


class FakeSummariser:
    model = "fake"
    num_ctx = 32768

    def __init__(self) -> None:
        self.prompts: list[Prompt] = []

    def summarise(self, prompt: Prompt, on_text: object = None) -> api.Summary:
        self.prompts.append(prompt)
        return api.Summary("  Ship it.  \n\n")

    def complete_json(self, prompt: Prompt, schema: object) -> str:
        self.prompts.append(prompt)
        return '{"title": "  Nimbus ships.  ", "tags": ["#Nimbus", "Release Plan", "2026", "nimbus"]}'


def test_suggest_labels_sends_the_known_tags_and_writes_labels_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config_dir = paul_config(tmp_path / "config")
    settings = config.load(config_dir)
    sessions = settings.general.sessions_path
    earlier = api.Session.open(shutil.copytree(FIXTURE, sessions / "2026-12-12_090000"))
    meta = earlier.read_meta()
    earlier.write_meta(replace(meta, session=replace(meta.session, id="2026-12-12_090000")))
    earlier.write_labels(Labels("Old", ("pricing", "nimbus")))
    session = api.Session.open(shutil.copytree(FIXTURE, sessions / FIXTURE.name))
    fake = FakeSummariser()
    labels = api.suggest_labels(session, "meeting", settings=settings, summariser=fake)
    assert labels == Labels("Nimbus ships", ("nimbus", "release-plan"))
    assert session.read_labels() == labels
    [prompt] = fake.prompts
    assert "Known tags: nimbus, pricing\n" in prompt.user
    assert "The user named the session: Sprint planning: Nimbus\n" in prompt.user
    assert "We agreed to ship Nimbus before Friday." in prompt.user


def test_suggest_labels_needs_a_summary(tmp_path: Path):
    session = api.Session.open(shutil.copytree(FIXTURE, tmp_path / FIXTURE.name))
    session.summary_path.unlink()
    with pytest.raises(api.SummaryError, match="no summary"):
        api.suggest_labels(session, "meeting", config_dir=paul_config(tmp_path / "config"), summariser=FakeSummariser())


def test_the_suggested_title_names_an_untitled_note_and_its_folder(tmp_path: Path):
    session = api.Session.open(shutil.copytree(FIXTURE, tmp_path / FIXTURE.name))
    meta = session.read_meta()
    session.write_meta(replace(meta, session=replace(meta.session, title=None, slug=None)))
    session.write_labels(Labels("Nimbus ships", ("nimbus",)))
    settings = settings_for(tmp_path, "new", folder="meetings/{{ slug }}")
    path = api.write(session, "one_on_one", settings=settings, config_dir=tmp_path)
    assert path == tmp_path / "vault" / "meetings" / "nimbus-ships" / "2026-12-13 Nimbus ships.md"
    assert 'tags: ["nimbus"]\n' in path.read_text(encoding="utf-8")


def test_summarise_sends_the_dictionary_and_writes_summary_md(tmp_path: Path):
    config_dir = paul_config(tmp_path / "config")
    text = (config_dir / "config.toml").read_text(encoding="utf-8")
    text = text.replace("terms = []", 'terms = ["Nimbus"]').replace("replace = {}", 'replace = { "sam" = "Sam" }')
    (config_dir / "config.toml").write_text(text, encoding="utf-8")
    session = api.Session.open(shutil.copytree(FIXTURE, tmp_path / FIXTURE.name))
    fake = FakeSummariser()
    summary = api.summarise(session, "meeting", config_dir=config_dir, summariser=fake)
    assert summary.text == "  Ship it.  \n\n"
    assert session.read_summary() == "Ship it.\n"
    [prompt] = fake.prompts
    assert "Session type: Meeting\n" in prompt.user
    assert "Spell these names and terms like this: Nimbus, Sam\n" in prompt.user


def test_summarise_leaves_out_the_dictionary_when_send_dictionary_is_false(tmp_path: Path):
    config_dir = paul_config(tmp_path / "config")
    text = (config_dir / "config.toml").read_text(encoding="utf-8")
    text = text.replace("terms = []", 'terms = ["Nimbus"]').replace("send_dictionary = true", "send_dictionary = false")
    (config_dir / "config.toml").write_text(text, encoding="utf-8")
    session = api.Session.open(shutil.copytree(FIXTURE, tmp_path / FIXTURE.name))
    fake = FakeSummariser()
    api.summarise(session, "meeting", config_dir=config_dir, summariser=fake)
    assert "Spell" not in fake.prompts[0].user


def test_write_fills_the_folder_placeholders_and_makes_the_folders(tmp_path: Path):
    session = api.Session.open(FIXTURE)
    settings = settings_for(tmp_path, "new", folder="meetings/{{ date }}/{{ slug }}")
    path = api.write(session, "one_on_one", settings=settings, config_dir=tmp_path)
    folder = tmp_path / "vault" / "meetings" / "2026-12-13" / "sprint-planning-nimbus"
    assert path == folder / "2026-12-13 Sprint planning Nimbus.md"
