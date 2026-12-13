"""The library API. Every other module is internal and can change without notice."""

import builtins
from pathlib import Path
from typing import Self

from smolscribe import config
from smolscribe.model import Utterance
from smolscribe.process.merge import merge
from smolscribe.render.render import render_note
from smolscribe.store import session as store

__all__ = ["Session", "Utterance", "config", "render"]


class Session(store.Session):
    @classmethod
    def list(cls, root: Path | None = None) -> builtins.list[Self]:
        """Oldest first. `root` defaults to `sessions_dir` in the config."""
        folder = config.load().general.sessions_path if root is None else root
        return [cls(found.path) for found in store.list_sessions(folder)]


def render(session: store.Session, profile: str, *, config_dir: Path | None = None) -> str:
    """The Markdown note for a session that has a transcript, with the template of the named profile.

    A template in the user templates folder wins over a shipped template with the same name.
    """
    settings = config.load(config_dir)
    chosen = settings.profile(profile)
    timeline = merge(session.read_transcript(), session.read_events(), user_name=settings.general.user_name)
    summary = session.summary_path.read_text(encoding="utf-8") if session.summary_path.is_file() else None
    return render_note(
        session.read_meta(),
        timeline,
        summary,
        template=chosen.template,
        template_dirs=[config.templates_dir(config_dir)],
    )
