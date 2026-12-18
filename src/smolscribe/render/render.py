"""Renders a merged session to a Markdown note with a Jinja template (handoff §7.5, D8)."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, PackageLoader, StrictUndefined

from smolscribe.model import Bookmark, Labels, Meta, Note
from smolscribe.process.merge import Annotation, Line, Paused, Timeline, merge
from smolscribe.store.session import Session

DEFAULT_TEMPLATE = "default.md.j2"


@dataclass(frozen=True)
class RunningNote:
    name: str
    appending: bool


@dataclass(frozen=True)
class Block:
    """One item of the note body. Only notes and bookmarks have a `block_id`, so key points can link to them."""

    kind: Literal["line", "note", "bookmark", "paused"]
    clock: str
    text: str = ""
    speaker: str | None = None
    block_id: str | None = None
    until: str | None = None


def clock(seconds: float) -> str:
    """`00:52` under one hour, `01:02:03` from one hour."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def render_note(
    meta: Meta,
    timeline: Timeline,
    summary: str | None = None,
    *,
    template: str = DEFAULT_TEMPLATE,
    template_dirs: Sequence[Path] = (),
    running_note: RunningNote | None = None,
    tags: Sequence[str] = (),
) -> str:
    """A template in `template_dirs` wins over a shipped template with the same name."""
    session = meta.session
    ids = _BlockIds(None if running_note is None else session.id.replace("_", "-"))
    before = [_annotation_block(a, ids) for a in timeline.before]
    body = [_line_block(e) if isinstance(e, Line) else _annotation_block(e, ids) for e in timeline.entries]
    context = {
        "running_note": running_note,
        "title": session.title or session.id,
        "tags": list(tags),
        "date": session.created.strftime("%Y-%m-%d"),
        "time": session.created.strftime("%H:%M"),
        "profile": session.profile,
        "duration": None if session.duration_s is None else _duration(session.duration_s),
        "participants": _participants(timeline),
        "consent": None if meta.consent is None else meta.consent.confirmed_at.strftime("%Y-%m-%dT%H:%M"),
        "summary": summary.strip() if summary and summary.strip() else None,
        "key_points": [b for b in before + body if b.block_id is not None],
        "before": before,
        "body": body,
    }
    return _environment(template_dirs).get_template(template).render(context)


def render_session(
    session: Session,
    *,
    user_name: str,
    template: str = DEFAULT_TEMPLATE,
    template_dirs: Sequence[Path] = (),
    running_note: RunningNote | None = None,
) -> str:
    timeline = merge(session.read_transcript(), session.read_timeline_events(), user_name=user_name)
    labels = session.read_labels()
    return render_note(
        with_suggested_title(session.read_meta(), labels),
        timeline,
        session.read_summary(),
        template=template,
        template_dirs=template_dirs,
        running_note=running_note,
        tags=labels.tags,
    )


def with_suggested_title(meta: Meta, labels: Labels) -> Meta:
    if meta.session.title or not labels.title:
        return meta
    return replace(meta, session=replace(meta.session, title=labels.title, slug=slug(labels.title)))


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")


def note_stem(meta: Meta) -> str:
    """The note's file name without `.md`, for example `2026-12-13 Sprint planning`."""
    return f"{meta.session.created:%Y-%m-%d} {meta.session.title or meta.session.id}"


def _environment(template_dirs: Sequence[Path]) -> Environment:
    loaders = [FileSystemLoader(list(template_dirs)), PackageLoader("smolscribe.render")]
    env = Environment(
        loader=ChoiceLoader(loaders),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    env.filters["yaml"] = _yaml_string
    env.filters["quote"] = _quote
    return env


def _yaml_string(value: str) -> str:
    """A JSON string is a valid YAML double-quoted string, so a title with a colon or quote stays one value."""
    return json.dumps(value, ensure_ascii=False)


def _quote(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())


def _duration(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


def _participants(timeline: Timeline) -> list[str]:
    seen = dict.fromkeys(e.speaker for e in timeline.entries if isinstance(e, Line))
    return list(seen)


def _line_block(line: Line) -> Block:
    return Block("line", clock(line.utterance.start), text=line.utterance.text, speaker=line.speaker)


def _annotation_block(annotation: Annotation, ids: "_BlockIds") -> Block:
    match annotation:
        case Note(t, text):
            return Block("note", clock(t), text=text, block_id=ids.next(t))
        case Bookmark(t, label):
            return Block("bookmark", clock(t), text=label, block_id=ids.next(t))
        case Paused(start, end):
            return Block("paused", clock(start), until=None if end is None else clock(end))


class _BlockIds:
    """Obsidian block IDs allow only letters, digits and dashes."""

    def __init__(self, prefix: str | None) -> None:
        self._prefix = "" if prefix is None else f"{prefix}-"
        self._used: set[str] = set()

    def next(self, t: float) -> str:
        base = f"{self._prefix}t-" + clock(t).replace(":", "-")
        block_id, count = base, 1
        while block_id in self._used:
            count += 1
            block_id = f"{base}-{count}"
        self._used.add(block_id)
        return block_id
