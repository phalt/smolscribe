"""The library API. Every other module is internal and can change without notice."""

import builtins
from pathlib import Path
from typing import Self

from smolscribe import config
from smolscribe.asr.base import Transcriber
from smolscribe.model import Utterance
from smolscribe.recording import LiveRecording, Recordings
from smolscribe.render.render import RunningNote, note_stem, render_session
from smolscribe.store import session as store
from smolscribe.wrapup import Cancelled, Choices, ProfileChoice, Step, Written
from smolscribe.writers.file import FileWriter

__all__ = [
    "Cancelled",
    "Choices",
    "LiveRecording",
    "ProfileChoice",
    "Recordings",
    "Session",
    "Step",
    "Transcriber",
    "Utterance",
    "Written",
    "config",
    "render",
    "write",
]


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
    return _render(session, chosen, settings, config_dir)


def write(
    session: store.Session,
    profile: str | None = None,
    *,
    name: str | None = None,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
) -> Path:
    """Writes the note into the vault and returns its path. It never changes a file that exists (D5).

    A `new` profile writes a new note. `name` defaults to the date and the title, and an existing name gets
    ` 2`, ` 3` and so on. An `append` profile adds the session at the end of the note `name`, and creates the
    note if it does not exist.
    """
    settings = settings or config.load(config_dir)
    chosen = settings.profile(profile or default_profile(session, settings))
    writer = FileWriter(settings.general.vault_path)
    folder = chosen.folder or settings.general.default_folder
    if chosen.write == "new":
        return writer.write(
            folder, name or note_stem(session.read_meta()), _render(session, chosen, settings, config_dir)
        )
    if not name:
        raise ValueError(f"the {chosen.name!r} profile adds each session to one note, so it needs a note name")
    return writer.append(
        folder,
        name,
        lambda appending: _render(session, chosen, settings, config_dir, RunningNote(name, appending)),
    )


def _render(
    session: store.Session,
    profile: config.Profile,
    settings: config.Config,
    config_dir: Path | None,
    running_note: RunningNote | None = None,
) -> str:
    return render_session(
        session,
        user_name=settings.general.user_name,
        template=profile.template,
        template_dirs=[config.templates_dir(config_dir)],
        running_note=running_note,
    )


def default_profile(session: store.Session, settings: config.Config) -> str:
    meta = session.read_meta()
    if meta.session.profile in settings.profiles:
        return meta.session.profile
    wanted = "voice_note" if meta.consent is None else "meeting"
    return wanted if wanted in settings.profiles else next(iter(settings.profiles))
