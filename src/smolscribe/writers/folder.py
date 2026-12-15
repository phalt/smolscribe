from datetime import datetime

from jinja2 import Environment, StrictUndefined, TemplateError

from smolscribe.model import SessionInfo
from smolscribe.writers.file import safe_stem

_ENV = Environment(undefined=StrictUndefined, autoescape=False)
_SAMPLE = SessionInfo(id="2026-01-02_030405", created=datetime(2026, 1, 2, 3, 4, 5), title="Sample", slug="sample")


def note_folder(pattern: str, session: SessionInfo) -> str:
    if "{" not in pattern:
        return pattern
    created = session.created
    values = {
        "date": f"{created:%Y-%m-%d}",
        "year": f"{created:%Y}",
        "month": f"{created:%m}",
        "day": f"{created:%d}",
        "title": session.title or session.id,
        "slug": session.slug or session.id,
        "profile": session.profile or "",
    }
    clean = {key: safe_stem(value) if value else "" for key, value in values.items()}
    return _ENV.from_string(pattern).render(clean)


def folder_error(pattern: str) -> str | None:
    try:
        note_folder(pattern, _SAMPLE)
    except TemplateError as error:
        return f"{pattern!r}: {error}"
    return None
