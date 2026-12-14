"""Seeds the shipped templates into a folder, and renders a template with sample data to preview it."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jinja2

from smolscribe import config
from smolscribe.model import Bookmark, Channel, Consent, Meta, Note, SessionInfo, Utterance
from smolscribe.process.merge import Annotation, Line, Paused, Timeline
from smolscribe.render.render import RunningNote, render_note
from smolscribe.writers.file import FileWriter

SAMPLE_TITLE = "Sprint planning"
SAMPLE_CREATED = datetime(2026, 12, 14, 10, 0, tzinfo=timezone(timedelta(0)))
SAMPLE_RUNNING_NOTE = "Weekly sync"
SAMPLE_SUMMARY = """\
The team agreed to ship the export fix on Thursday. Alex owns the release notes.

- Sam checks the Safari bug before Wednesday.
- The next planning session moves to Monday."""


@dataclass(frozen=True)
class Seeded:
    folder: Path
    copied: list[str]
    skipped: list[str]
    profiles: list[str]


def seed(folder: Path, config_dir: Path | None = None) -> Seeded:
    """Copies each shipped template into `folder` without its `.j2`, so Obsidian opens it as a note, and copies the
    templates of the old templates folder. A file that exists stays as it is (D5). Then sets `templates_dir` to
    `folder`, and moves each profile that uses a shipped template to the copy.
    """
    settings = config.load(config_dir)
    folder = folder.expanduser().absolute()
    folder.mkdir(parents=True, exist_ok=True)
    old = config.templates_dir(settings.general, config_dir)
    own = [] if old.resolve() == folder.resolve() else config.user_templates(old)
    # A user template with a shipped name replaces that shipped template, so it moves with its name.
    names = {
        t.name: t.name.removesuffix(".j2")
        for t in config.SHIPPED_TEMPLATES.iterdir()
        if t.name.endswith(".j2") and t.name not in {p.name for p in own}
    }
    copies = [(config.SHIPPED_TEMPLATES.joinpath(n), names[n]) for n in sorted(names)]
    copies += [(path, path.name) for path in own]
    copied: list[str] = []
    skipped: list[str] = []
    for source, name in copies:
        try:
            with (folder / name).open("xb") as file:
                file.write(source.read_bytes())
            copied.append(name)
        except FileExistsError:
            skipped.append(name)

    profiles = {
        key: replace(p, template=names[p.template]) if p.template in names else p
        for key, p in settings.profiles.items()
    }
    moved = [key for key in profiles if profiles[key] != settings.profiles[key]]
    general = replace(settings.general, templates_dir=home_relative(folder))
    config.save(replace(settings, general=general, profiles=profiles), config_dir)
    return Seeded(folder, copied, skipped, moved)


class TemplateError(ValueError):
    """A template that does not exist, does not parse, or fails with the sample data."""


def preview(
    template: str,
    out: Path,
    *,
    append: bool = False,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
) -> Path:
    """Writes `render_preview` to a new note in `out`. An existing note stays as it is: the preview goes to
    `<name> preview 2.md` and so on.
    """
    content = render_preview(template, append=append, settings=settings, config_dir=config_dir)
    stem = template.removesuffix(".j2").removesuffix(".md")
    return FileWriter(out.expanduser()).write(".", f"{stem} preview", content)


def render_preview(
    template: str,
    *,
    append: bool = False,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
) -> str:
    """`template` with a sample session. With `append`, the note holds two sample sessions, as an `append` profile
    writes them. Raises TemplateError.
    """
    settings = settings or config.load(config_dir)
    folder = config.templates_dir(settings.general, config_dir)
    if not config.template_exists(template, folder):
        raise TemplateError(f"no template {template!r} in {folder} or in the shipped templates")
    meta, timeline = sample(settings.general.user_name)

    def render(running_note: RunningNote | None, meta: Meta = meta) -> str:
        return render_note(
            meta, timeline, SAMPLE_SUMMARY, template=template, template_dirs=[folder], running_note=running_note
        )

    try:
        if not append:
            return render(None)
        first = render(RunningNote(SAMPLE_RUNNING_NOTE, appending=False))
        return first + render(RunningNote(SAMPLE_RUNNING_NOTE, appending=True), _later(meta, days=7))
    except jinja2.TemplateSyntaxError as error:
        raise TemplateError(f"{error.name or template} line {error.lineno}: {error.message}") from error
    except jinja2.TemplateError as error:
        raise TemplateError(f"{template}: {error.message or error}") from error


def template_list(settings: config.Config, config_dir: Path | None = None) -> list[tuple[str, bool]]:
    """Each template name, and True for a template in the templates folder."""
    own = {p.name for p in config.user_templates(config.templates_dir(settings.general, config_dir))}
    return [(name, name in own) for name in config.template_names(config.templates_dir(settings.general, config_dir))]


def sample(user_name: str) -> tuple[Meta, Timeline]:
    """A short meeting with three speakers, notes, bookmarks, a pause and a note before the first words."""
    meta = Meta(
        session=SessionInfo(
            id="2026-12-14_100000",
            created=SAMPLE_CREATED,
            title=SAMPLE_TITLE,
            profile="meeting",
            ended_at=SAMPLE_CREATED + timedelta(minutes=24, seconds=31),
            duration_s=1471.0,
        ),
        consent=Consent(confirmed_at=SAMPLE_CREATED, participants_consent=True, self_confirmed=True),
    )
    lines: list[tuple[float, Channel, str, str]] = [
        (12.0, "mic", user_name, "Morning. Let's start with the export bug."),
        (19.5, "system", "Alex", "The fix is in review. It needs one more test on Safari."),
        (31.0, "system", "Sam", "I can check Safari today."),
        (44.2, "mic", user_name, "Good. Can we ship it on Thursday?"),
        (52.8, "system", "Alex", "Yes, if the test passes. I will write the release notes."),
        (420.0, "system", "Sam", "Back to planning. Monday works better for the next session."),
        (431.5, "mic", user_name, "Agreed. Monday at ten."),
    ]
    entries: list[Line | Annotation] = [
        Line(Utterance(f"u{i}", t, t + 5, channel, text, text), speaker)
        for i, (t, channel, speaker, text) in enumerate(lines)
    ]
    entries.insert(3, Note(33.0, "Sam owns the Safari check."))
    entries.insert(6, Bookmark(55.0, "Ship on Thursday"))
    entries.insert(7, Paused(120.0, 410.0))
    return meta, Timeline(before=(Note(2.0, "Agenda: export bug, next planning date."),), entries=tuple(entries))


def _later(meta: Meta, *, days: int) -> Meta:
    created = meta.session.created + timedelta(days=days)
    return replace(meta, session=replace(meta.session, id=f"{created:%Y-%m-%d_%H%M%S}", created=created))


def home_relative(path: Path) -> str:
    """`~/Vault/Templates` reads better in the config than `/Users/paul/Vault/Templates`."""
    home = Path.home()
    return f"~/{path.relative_to(home).as_posix()}" if path.is_relative_to(home) else str(path)
