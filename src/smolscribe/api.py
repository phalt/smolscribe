"""The library API. Every other module is internal and can change without notice."""

import builtins
from pathlib import Path
from typing import Self

from smolscribe import config
from smolscribe.asr.base import Transcriber
from smolscribe.model import Utterance
from smolscribe.render.render import render_session
from smolscribe.store import session as store

__all__ = ["Session", "Transcriber", "Utterance", "config", "render"]


class Session(store.Session):
    @classmethod
    def list(cls, root: Path | None = None) -> builtins.list[Self]:
        """Oldest first. `root` defaults to `sessions_dir` in the config."""
        folder = config.load().general.sessions_path if root is None else root
        return [cls(found.path) for found in store.list_sessions(folder)]


def render(
    session: store.Session,
    profile: str | None = None,
    *,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
) -> str:
    """The Markdown note for a session that has a transcript, with the template of the profile.

    `profile` defaults to the profile in `meta.toml`. Without one, a session with consent is a `meeting` and a
    session without consent is a `voice_note`. `settings` defaults to the config in `config_dir`. A template in the
    user templates folder wins over a shipped template with the same name.
    """
    settings = settings or config.load(config_dir)
    chosen = settings.profile(profile or default_profile(session, settings))
    return render_session(
        session,
        user_name=settings.general.user_name,
        template=chosen.template,
        template_dirs=[config.templates_dir(config_dir)],
    )


def default_profile(session: store.Session, settings: config.Config) -> str:
    meta = session.read_meta()
    if meta.session.profile in settings.profiles:
        return meta.session.profile
    wanted = "voice_note" if meta.consent is None else "meeting"
    return wanted if wanted in settings.profiles else next(iter(settings.profiles))
