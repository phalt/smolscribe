"""After stop: the wizard choices, processing with progress, and the write to the vault (P10)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from smolscribe import api, config
from smolscribe import sessions as session_list
from smolscribe.ask.service import Ask
from smolscribe.asr.audio import wav_seconds
from smolscribe.asr.base import open_splitter, open_transcriber
from smolscribe.asr.cache import model_on_disk
from smolscribe.asr.catalog import VOICES
from smolscribe.asr.dictionary import Dictionary
from smolscribe.finds import claim_item
from smolscribe.model import Channel, Retention
from smolscribe.process.pipeline import channel_wavs, keep_reviewed_transcript, transcribe_session
from smolscribe.process.voices import one_person, update_voices
from smolscribe.render.render import slug
from smolscribe.review import Review
from smolscribe.settings import Settings, vault_folders
from smolscribe.writers.folder import note_folder

Step = Literal["mic", "system", "voices", "summary", "write"]


@dataclass(frozen=True)
class ProfileChoice:
    name: str
    label: str
    folder: str
    append: bool
    summary: bool


@dataclass(frozen=True)
class Choices:
    """What the wizard asks. `note` is the running note of an `append` profile (D32), else None."""

    profile: str
    title: str
    folder: str
    note: str | None
    keep_audio: bool
    summary: bool
    voices: bool = True


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Summarised:
    """`title` is the suggested title when the user typed none (D59). The app shows it in an input before the write."""

    summary_error: str | None = None
    labels_error: str | None = None
    title: str | None = None


@dataclass(frozen=True)
class Written:
    """`path` is the note in the vault. When the write fails, `path` is None, `error` says why, and the note is
    in `fallback` in the session folder (handoff §13). `summary_error` says why there is no summary. `item` is what
    Smol found in this session (D62).
    """

    path: Path | None
    fallback: Path | None = None
    error: str | None = None
    summary_error: str | None = None
    tags: tuple[str, ...] = ()
    labels_error: str | None = None
    item: str | None = None


class WrapUp:
    """One stopped session, from the wizard to the vault. `transcriber`, `splitter`, `on_disk` and `today` are for
    tests.
    """

    def __init__(
        self,
        session: api.Session,
        settings: config.Config,
        *,
        transcriber: Callable[[], api.Transcriber] | None = None,
        splitter: Callable[[], api.Splitter] | None = None,
        on_disk: Callable[[str], bool] = model_on_disk,
        summariser: api.Summariser | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.session = session
        self.settings = settings
        self._transcriber = transcriber
        self._splitter = splitter
        self._on_disk = on_disk
        self._summariser = summariser
        self._today = today

    @property
    def path(self) -> Path:
        return self.session.path

    @property
    def duration(self) -> float:
        """An unfinished session has no `duration_s` (D6), so it comes from the audio."""
        saved = self.session.read_meta().session.duration_s
        if saved is not None:
            return saved
        return max((wav_seconds(wav) for wav in channel_wavs(self.session).values()), default=0.0)

    @property
    def channels(self) -> list[Channel]:
        return list(channel_wavs(self.session))

    @property
    def voices(self) -> bool:
        """The voice split runs after the transcript (D54)."""
        if "system" not in self.channels or not self.settings.asr.voices:
            return False
        return self.session.voices_path.is_file() or self._splitter is not None or self._on_disk(VOICES.repo)

    @property
    def profiles(self) -> list[ProfileChoice]:
        default = self.settings.general.default_folder.strip("/")
        return [
            ProfileChoice(p.name, p.label, p.folder.strip("/") or default, p.write == "append", p.summary)
            for p in self.settings.profiles.values()
        ]

    @property
    def ask_keep_audio(self) -> bool:
        return self.settings.general.ask_keep_audio

    @property
    def retention_days(self) -> int:
        return self.settings.general.audio_retention_days

    @property
    def summary_ready(self) -> bool:
        llm = self.settings.llm
        return self._summariser is not None or (llm.enabled and bool(llm.model))

    @property
    def auto_title(self) -> bool:
        return self.settings.llm.title_and_tags

    def defaults(self) -> Choices:
        meta = self.session.read_meta()
        name = api.default_profile(self.session, self.settings)
        profile = next(p for p in self.profiles if p.name == name)
        keep = meta.retention.keep_audio if meta.retention is not None else False
        return Choices(
            profile=name,
            title=meta.session.title or "",
            folder=profile.folder,
            note=None,
            keep_audio=keep,
            summary=profile.summary and self.summary_ready,
            voices=self.voices and not one_person(self.session.read_events()),
        )

    def folders(self) -> list[str]:
        return vault_folders(self.settings.general.vault_path)

    def notes(self, folder: str) -> list[str]:
        """The Markdown notes in a vault folder, newest first, without `.md`."""
        path = self.settings.general.vault_path / note_folder(folder, self.session.read_meta().session)
        if not path.is_dir():
            return []
        notes = [p for p in path.iterdir() if p.suffix == ".md" and p.is_file() and not p.name.startswith(".")]
        return [p.stem for p in sorted(notes, key=lambda p: p.stat().st_mtime, reverse=True)]

    def model_ready(self) -> bool:
        return self._transcriber is not None or model_on_disk(self.settings.asr.model)

    def save(self, choices: Choices) -> None:
        """Writes the choices to `meta.toml`, so a quit after the wizard loses nothing."""
        meta = self.session.read_meta()
        title = choices.title or None
        info = replace(meta.session, title=title, slug=slug(title) if title else None, profile=choices.profile)
        kept = meta.retention or Retention(keep_audio=False)
        if choices.keep_audio:
            retention = replace(kept, keep_audio=True, delete_after=None)
        else:
            retention = replace(
                kept, keep_audio=False, delete_after=self._today() + timedelta(days=self.retention_days)
            )
        self.session.write_meta(replace(meta, session=info, retention=retention))

    def transcribe(self, choices: Choices, progress: Callable[[Step, float], None]) -> None:
        """Saves the choices, then writes `transcript.jsonl` and the voices of its call lines (D54). A reviewed
        transcript is copied to `transcript.prev.jsonl` first (D27). Raises Cancelled when `progress` raises it,
        before the transcript changes.
        """
        self.save(choices)
        settings = self.settings
        opener = self._transcriber or (lambda: open_transcriber(settings.asr.backend, settings.asr.model))
        transcriber = opener()
        dictionary = Dictionary(settings.dictionary.terms, settings.dictionary.replace)
        keep_reviewed_transcript(self.session)
        transcribe_session(self.session, transcriber, dictionary, datetime.now().astimezone(), progress)
        if self.voices and choices.voices:
            opener = self._splitter or open_splitter
            update_voices(self.session, opener, lambda fraction: progress("voices", fraction))

    def review(self) -> Review:
        return Review(self.session, self.settings.general.user_name)

    def summarise(self, choices: Choices, progress: Callable[[Step, float], None]) -> Summarised:
        """Runs the summary, then the title and tags, when `choices.summary` is true."""
        if not choices.summary:
            return Summarised()
        summary_error = self._summary_error(choices, progress)
        labels_error = None if summary_error else self._suggest_labels(choices)
        progress("summary", 1.0)
        suggested = None if choices.title or summary_error or labels_error else self.session.read_labels().title
        return Summarised(summary_error, labels_error, suggested)

    def write(
        self, choices: Choices, progress: Callable[[Step, float], None], summarised: Summarised | None = None
    ) -> Written:
        """Writes the note from the session files, with the title in `choices`."""
        summarised = summarised or Summarised()
        summary_error, labels_error = summarised.summary_error, summarised.labels_error
        self._save_title(choices.title or None)
        progress("write", 0.0)
        settings = self.settings
        profile = settings.profile(choices.profile)
        if profile.folder != choices.folder:
            profile = replace(profile, folder=choices.folder)
            settings = replace(settings, profiles={**settings.profiles, profile.name: profile})
        try:
            path = api.write(self.session, profile.name, name=choices.note, settings=settings)
        except (OSError, ValueError) as error:
            self.session.write_note(api.render(self.session, profile.name, settings=settings))
            return Written(
                None,
                fallback=self.session.note_path,
                error=str(error),
                summary_error=summary_error,
                labels_error=labels_error,
            )
        self._record_note_written(datetime.now().astimezone())
        progress("write", 1.0)
        tags = self.session.read_labels().tags
        item = claim_item(self.session, self._today())
        return Written(path, summary_error=summary_error, tags=tags, labels_error=labels_error, item=item)

    def _save_title(self, title: str | None) -> None:
        meta = self.session.read_meta()
        if title != meta.session.title:
            info = replace(meta.session, title=title, slug=slug(title) if title else None)
            self.session.write_meta(replace(meta, session=info))

    def _record_note_written(self, now: datetime) -> None:
        meta = self.session.read_meta()
        retention = meta.retention or Retention(keep_audio=False)
        self.session.write_meta(replace(meta, retention=replace(retention, note_written_at=now)))

    def _suggest_labels(self, choices: Choices) -> str | None:
        if not self.settings.llm.title_and_tags:
            return None
        try:
            api.suggest_labels(self.session, choices.profile, settings=self.settings, summariser=self._summariser)
        except api.SummaryError as error:
            return str(error)
        return None

    def _summary_error(self, choices: Choices, progress: Callable[[Step, float], None]) -> str | None:
        progress("summary", 0.0)
        try:
            api.summarise(
                self.session,
                choices.profile,
                settings=self.settings,
                summariser=self._summariser,
                on_text=lambda _: progress("summary", 0.5),
            )
        except api.SummaryError as error:
            return str(error)
        return None


class Backend(api.Recordings):
    """The TUI's backend: recordings, then the wrap-up of each one."""

    def wrap_up(self, path: Path) -> WrapUp:
        return WrapUp(api.Session.open(path), self.settings)

    def sessions(self) -> list[session_list.SessionRow]:
        return session_list.rows(self.settings.general.sessions_path)

    def delete_audio(self, path: Path) -> int:
        return session_list.delete_audio(path, datetime.now().astimezone())

    def delete_transcript(self, path: Path) -> int:
        return session_list.delete_transcript(path, datetime.now().astimezone())

    def expire_audio(self) -> session_list.Expired:
        return session_list.expire(self.settings.general.sessions_path, datetime.now().astimezone())

    def expire_transcripts(self) -> session_list.Expired:
        general = self.settings.general
        now = datetime.now().astimezone()
        return session_list.expire_transcripts(general.sessions_path, now, general.transcript_retention_days)

    def ask(self) -> Ask:
        return Ask(self.settings)

    @property
    def editor(self) -> Settings:
        return Settings(on_change=self._use_settings)
