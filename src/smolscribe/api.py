"""The layer that the CLI and the TUI call. It is not a public API."""

import builtins
from collections.abc import Callable
from pathlib import Path
from typing import Self

from smolscribe import config
from smolscribe.asr.base import Splitter, Transcriber
from smolscribe.model import Labels, Utterance
from smolscribe.recording import LiveRecording, Recordings
from smolscribe.render.render import RunningNote, note_stem, render_session, with_suggested_title
from smolscribe.store import session as store
from smolscribe.store.fields import FormatError
from smolscribe.summary.base import Summariser, Summary, SummaryError, check_fits
from smolscribe.summary.labels import SCHEMA, build_labels_prompt, known_tags, parse_labels
from smolscribe.summary.ollama import OllamaSummariser
from smolscribe.summary.prompt import build_prompt, instructions
from smolscribe.writers.file import FileWriter
from smolscribe.writers.folder import note_folder

__all__ = [
    "LiveRecording",
    "Recordings",
    "Session",
    "Splitter",
    "Summariser",
    "Summary",
    "SummaryError",
    "Transcriber",
    "Utterance",
    "config",
    "render",
    "suggest_labels",
    "summarise",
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
    pattern = chosen.folder.strip("/") or settings.general.default_folder.strip("/")
    meta = with_suggested_title(session.read_meta(), session.read_labels())
    folder = note_folder(pattern, meta.session)
    if chosen.write == "new":
        return writer.write(folder, name or note_stem(meta), _render(session, chosen, settings, config_dir))
    if not name:
        raise ValueError(f"the {chosen.name!r} profile adds each session to one note, so it needs a note name")
    return writer.append(
        folder,
        name,
        lambda appending: _render(session, chosen, settings, config_dir, RunningNote(name, appending)),
    )


def summarise(
    session: store.Session,
    profile: str | None = None,
    *,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
    summariser: Summariser | None = None,
    on_text: Callable[[str], object] | None = None,
) -> Summary:
    """Summarises a session that has a transcript, and writes `summary.md` in the session folder.

    `summariser` defaults to Ollama with the `[llm]` settings. Raises SummaryError, and keeps the old `summary.md`,
    when Ollama is down, the model is missing, or the prompt is too long for `num_ctx` (D26).
    """
    settings = settings or config.load(config_dir)
    chosen = settings.profile(profile or default_profile(session, settings))
    llm = settings.llm
    summariser = summariser or _ollama(llm)
    dictionary = settings.dictionary
    prompt = build_prompt(
        session,
        instructions=instructions(llm, config_dir),
        user_name=settings.general.user_name,
        profile_label=chosen.label,
        terms=[*dictionary.terms, *dictionary.replace.values()] if llm.send_dictionary else [],
    )
    check_fits(prompt, summariser.num_ctx)
    summary = summariser.summarise(prompt, on_text)
    session.write_summary(summary.text.strip() + "\n")
    return summary


def suggest_labels(
    session: store.Session,
    profile: str | None = None,
    *,
    settings: config.Config | None = None,
    config_dir: Path | None = None,
    summariser: Summariser | None = None,
) -> Labels:
    """Asks Ollama for a title and tags from `summary.md`, and writes them to `labels.toml` (D57).

    The tags of earlier sessions go in the prompt, so a subject keeps its tag. Raises SummaryError, and keeps the
    old `labels.toml`, when there is no summary or Ollama fails.
    """
    settings = settings or config.load(config_dir)
    chosen = settings.profile(profile or default_profile(session, settings))
    summary = session.read_summary()
    if not summary or not summary.strip():
        raise SummaryError("There is no summary to make a title and tags from.")
    summariser = summariser or _ollama(settings.llm)
    prompt = build_labels_prompt(
        summary,
        profile_label=chosen.label,
        title=session.read_meta().session.title,
        known_tags=known_tags(_earlier_labels(session, settings.general.sessions_path)),
    )
    labels = parse_labels(summariser.complete_json(prompt, SCHEMA))
    session.write_labels(labels)
    return labels


def _earlier_labels(session: store.Session, root: Path) -> builtins.list[Labels]:
    found = []
    for other in store.list_sessions(root):
        if other.path == session.path:
            continue
        try:
            found.append(other.read_labels())
        except (OSError, FormatError):
            continue
    return found


def _ollama(llm: config.LlmConfig) -> Summariser:
    if not llm.model:
        raise SummaryError("Set llm.model to the name of an Ollama model, for example one from: ollama list")
    return OllamaSummariser(llm.base_url, llm.model, llm.num_ctx)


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
        template_dirs=[config.templates_dir(settings.general, config_dir)],
        running_note=running_note,
    )


def default_profile(session: store.Session, settings: config.Config) -> str:
    meta = session.read_meta()
    if meta.session.profile in settings.profiles:
        return meta.session.profile
    wanted = "voice_note" if meta.consent is None else "meeting"
    return wanted if wanted in settings.profiles else next(iter(settings.profiles))
