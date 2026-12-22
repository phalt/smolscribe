"""A backend for the screens with no audio and no model. The time is set by the test."""

import threading
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from smolscribe import config
from smolscribe import templates as note_templates
from smolscribe.ask.answer import cited, quote
from smolscribe.ask.chunks import Chunk
from smolscribe.ask.index import Hit
from smolscribe.ask.service import Answer, AskError, Source
from smolscribe.asr.catalog import CATALOG, VOICES
from smolscribe.asr.dictionary import Dictionary
from smolscribe.asr.download import Progress
from smolscribe.config.file import defaults_text
from smolscribe.model import (
    AsrModel,
    Bookmark,
    Channel,
    Check,
    Consent,
    Event,
    LiveLine,
    Mute,
    Note,
    Pause,
    SpeakerMark,
)
from smolscribe.review import Review
from smolscribe.sessions import Expired, SessionRow
from smolscribe.store.session import Session
from smolscribe.tui.backend import LiveStatus, Mode
from smolscribe.wrapup import Choices, ProfileChoice, Step, Summarised, Written

MODELS = (*CATALOG["parakeet-mlx"], *CATALOG["onnx-nemotron"], VOICES)

PROFILES = [
    ProfileChoice("meeting", "Meeting", "Meetings/Inbox", append=False, summary=True),
    ProfileChoice("one_on_one", "1:1", "People", append=True, summary=False),
    ProfileChoice("voice_note", "Voice note", "Voice notes", append=False, summary=False),
]


@dataclass
class FakeRecording:
    path: Path
    voice_note: bool
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on", "parakeet-tdt-0.6b-v3"))
    paused: bool = False
    muted: bool = False
    now: float = 0.0
    events: list[Event] = field(default_factory=list)
    pending_lines: list[LiveLine] = field(default_factory=list)
    drafts: dict[Channel, str] = field(default_factory=dict)
    level: dict[Channel, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None
    stopped: bool = False
    past_speakers: list[str] = field(default_factory=list)

    def elapsed(self) -> float:
        return self.now

    def levels(self) -> dict[Channel, float]:
        channels: tuple[Channel, ...] = ("mic",) if self.voice_note else ("mic", "system")
        silent = {c for c in channels if self.paused or (self.muted and c == "mic")}
        return {c: 0.0 if c in silent else self.level.get(c, 0.0) for c in channels}

    def _add[E: Event](self, event: E) -> E:
        self.events.append(event)
        return event

    def note(self, text: str) -> Note:
        return self._add(Note(self.now, text))

    def bookmark(self, label: str) -> Bookmark:
        return self._add(Bookmark(self.now, label))

    def speaker(self, name: str) -> SpeakerMark:
        return self._add(SpeakerMark(self.now, name, "system"))

    def recent_speakers(self) -> list[str]:
        marked = [e.speaker for e in reversed(self.events) if isinstance(e, SpeakerMark)]
        return list(dict.fromkeys([*marked, *self.past_speakers]))

    def pause(self) -> Pause:
        self.paused = True
        return self._add(Pause(self.now, "start"))

    def resume(self) -> Pause:
        self.paused = False
        return self._add(Pause(self.now, "end"))

    def mute(self) -> Mute:
        self.muted = True
        return self._add(Mute(self.now, "start"))

    def unmute(self) -> Mute:
        self.muted = False
        return self._add(Mute(self.now, "end"))

    def check(self) -> list[str]:
        if self.error:
            raise RuntimeError(self.error)
        warnings, self.warnings = self.warnings, []
        return warnings

    def live_status(self) -> LiveStatus:
        return self.live

    def live_lines(self) -> list[LiveLine]:
        lines, self.pending_lines = self.pending_lines, []
        return lines

    def live_drafts(self) -> dict[Channel, str]:
        return self.drafts

    def stop(self) -> None:
        self.stopped = True


@dataclass
class FakeWrapUp:
    path: Path
    voice_note: bool = False
    duration: float = 252.0
    profiles: list[ProfileChoice] = field(default_factory=lambda: list(PROFILES))
    ask_keep_audio: bool = True
    retention_days: int = 7
    summary_ready: bool = True
    auto_title: bool = True
    suggested_title: str | None = None
    vault_folders: list[str] = field(default_factory=list)
    vault_notes: dict[str, list[str]] = field(default_factory=dict)
    model: bool = True
    voice_split: bool = False
    saved: list[Choices] = field(default_factory=list)
    processed: list[Choices] = field(default_factory=list)
    script: list[tuple[Step, float]] | None = None
    gate: threading.Event | None = None
    result: Written | None = None
    review_path: Path | None = None
    transcribed: int = 0
    written: list[Choices] = field(default_factory=list)

    @property
    def channels(self) -> list[Channel]:
        return ["mic"] if self.voice_note else ["mic", "system"]

    @property
    def voices(self) -> bool:
        return self.voice_split and not self.voice_note

    def defaults(self) -> Choices:
        name = "voice_note" if self.voice_note else "meeting"
        profile = next(p for p in self.profiles if p.name == name)
        summary = profile.summary and self.summary_ready
        return Choices(name, "", profile.folder, None, keep_audio=False, summary=summary, voices=self.voices)

    def folders(self) -> list[str]:
        return self.vault_folders

    def notes(self, folder: str) -> list[str]:
        return self.vault_notes.get(folder, [])

    def model_ready(self) -> bool:
        return self.model

    def save(self, choices: Choices) -> None:
        self.saved.append(choices)

    def transcribe(self, choices: Choices, progress: Callable[[Step, float], None]) -> None:
        self.processed.append(choices)
        script = self.script if self.script is not None else [(step, 1.0) for step in self.channels]
        for step, fraction in script:
            progress(step, fraction)
        while self.gate is not None and not self.gate.wait(0.05):
            progress(*script[-1])  # Each report can raise Cancelled.
        self.transcribed += 1

    def review(self) -> Review:
        assert self.review_path is not None, "set review_path with scenes.transcript"
        return Review(Session(self.review_path), "Paul")

    def summarise(self, choices: Choices, progress: Callable[[Step, float], None]) -> Summarised:
        if not choices.summary:
            return Summarised()
        progress("summary", 1.0)
        return Summarised(title=None if choices.title else self.suggested_title)

    def write(
        self, choices: Choices, progress: Callable[[Step, float], None], summarised: Summarised | None = None
    ) -> Written:
        self.written.append(choices)
        progress("write", 1.0)
        return self.result or Written(Path("~/Vault").expanduser() / choices.folder / f"2026-12-14 {choices.title}.md")


@dataclass
class FakeDownload:
    """Gives `steps` of bytes, then waits for `cancel` when `hold` is set. `error` fails it after the steps."""

    total: int
    steps: list[int] = field(default_factory=list)
    hold: bool = False
    error: str | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)
    shown: threading.Event = field(default_factory=threading.Event)

    def progress(self) -> Iterator[Progress]:
        yield Progress(0, self.total)
        for done in self.steps:
            yield Progress(done, self.total)
        self.shown.set()
        if self.hold:
            self.cancelled.wait(5)
        if self.error and not self.cancelled.is_set():
            raise RuntimeError(self.error)

    def cancel(self) -> None:
        self.cancelled.set()


@dataclass
class FakeModels:
    current: str = MODELS[0].repo
    installed: set[str] = field(default_factory=lambda: {MODELS[0].repo})
    next_download: FakeDownload | None = None
    downloads: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)

    def ready(self) -> bool:
        return self.current in self.installed

    def options(self) -> list[AsrModel]:
        return [replace(m, installed=m.repo in self.installed) for m in MODELS]

    def use(self, repo: str) -> None:
        if repo != VOICES.repo:
            self.current = repo

    def download(self, repo: str) -> FakeDownload:
        self.downloads.append(repo)
        size = next(m.size for m in MODELS if m.repo == repo)
        download = self.next_download or FakeDownload(size, [size])
        if not (download.hold or download.error):
            self.installed.add(repo)
        return download

    def delete(self, repo: str) -> int:
        assert repo != self.current
        self.deleted.append(repo)
        self.installed.discard(repo)
        return next(m.size for m in MODELS if m.repo == repo)


def default_settings() -> config.Config:
    return config.parse_config(defaults_text(), "test")


@dataclass
class FakeEditor:
    settings: config.Config = field(default_factory=default_settings)
    saved: list[config.Config] = field(default_factory=list)
    ollama: list[str] | None = field(default_factory=lambda: ["llama3.2:3b", "qwen2.5:14b", "qwen3:8b"])
    vault_folders: list[str] = field(default_factory=list)
    mic_devices: list[str] = field(default_factory=lambda: ["MacBook Pro Microphone", "Paul's AirPods Pro"])
    prompt_text: str = "Summarise the session."
    items: list[str] = field(default_factory=list)
    saved_prompts: list[str] = field(default_factory=list)
    session: tuple[str, str] | None = None
    reject: str | None = None
    template_dir: Path | None = None
    config_dir: Path = Path("/no-config")
    own_themes: dict[str, config.Palette] = field(default_factory=dict)
    theme_errors: dict[str, config.FormatError] = field(default_factory=dict)
    written: list[tuple[str, str, bool]] = field(default_factory=list)
    seeded: list[str] = field(default_factory=list)

    def load(self) -> config.Config:
        return self.settings

    def save(self, settings: config.Config) -> None:
        if self.reject:
            raise config.FormatError("config.toml", self.reject)
        self.settings = settings
        self.saved.append(settings)

    def templates(self, settings: config.Config) -> list[str]:
        return ["default.md.j2", "one-on-one.md.j2"]

    def config_folder(self) -> Path:
        return self.config_dir

    def found_items(self, settings: config.Config) -> list[str]:
        return self.items

    def themes(self) -> tuple[dict[str, config.Palette], dict[str, config.FormatError]]:
        return {**config.THEMES, **self.own_themes}, self.theme_errors

    def template_list(self, settings: config.Config) -> list[tuple[str, bool]]:
        own = sorted(p.name for p in self.template_dir.iterdir()) if self.template_dir else []
        return [(name, True) for name in own] + [("default.md.j2", False)]

    def render_template(self, settings: config.Config, name: str, *, append: bool) -> str:
        folder = str(self.template_dir or "/no-templates")
        here = replace(settings, general=replace(settings.general, templates_dir=folder))
        return note_templates.render_preview(name, append=append, settings=here)

    def write_template(self, settings: config.Config, name: str, folder: str, *, append: bool) -> Path:
        self.written.append((name, folder, append))
        return Path(folder) / f"{name.split('.')[0]} preview.md"

    def seed_templates(self, folder: str) -> tuple[note_templates.Seeded, config.Config]:
        self.seeded.append(folder)
        profiles = {k: replace(p, template="default.md") for k, p in self.settings.profiles.items()}
        general = replace(self.settings.general, templates_dir=folder)
        self.settings = replace(self.settings, general=general, profiles=profiles)
        return note_templates.Seeded(Path(folder), ["default.md"], [], list(profiles)), self.settings

    def folders(self, settings: config.Config) -> list[str]:
        return self.vault_folders

    def mics(self) -> list[str]:
        return self.mic_devices

    def ollama_models(self, settings: config.Config) -> list[str]:
        if self.ollama is None:
            raise RuntimeError(f"Ollama is not running at {settings.llm.base_url}")
        return self.ollama

    def test_sentence(self, replace: Mapping[str, str], text: str) -> list[tuple[str, bool]]:
        return Dictionary(replace=replace).spans(text)

    def one_word_sources(self, replace: Mapping[str, str]) -> list[str]:
        return Dictionary(replace=replace).one_word_sources()

    def prompt_file(self, settings: config.Config) -> Path:
        return Path("~/.config/smolscribe/prompts/summary.md")

    def prompt(self, settings: config.Config) -> str:
        return self.prompt_text

    def save_prompt(self, settings: config.Config, text: str) -> Path | None:
        self.prompt_text = text
        self.saved_prompts.append(text)
        return None

    def preview(self, settings: config.Config, text: str) -> tuple[str, str] | None:
        return self.session


OK_CHECKS = [
    Check("Platform", "ok", "darwin-arm64"),
    Check("macOS", "ok", "27.2.1"),
    Check("Microphone", "ok", "MacBook Pro Microphone"),
    Check("System audio", "ok", "Allowed"),
    Check("Disk", "ok", "212 GB free"),
    Check("ASR model", "ok", "parakeet-tdt-0.6b-v3"),
    Check("Ollama", "info", "Off"),
]


ASK_HITS = [
    Hit(
        1,
        Chunk(
            "Meetings/2026/12/2026-12-12 Pricing sync.md",
            "Pricing sync",
            "2026-12-12",
            "Transcript",
            "Transcript",
            "00:14:32",
            "**Jeremy** `00:14:32`: Pro goes to eight pounds a month, and annual stays at eighty.",
        ),
        0.71,
    ),
    Hit(
        2,
        Chunk(
            "Meetings/2026/12/2026-12-16 Weekly with Jeremy.md",
            "Weekly with Jeremy",
            "2026-12-16",
            "Summary",
            "Summary",
            "",
            "The student free tier waits until January.",
        ),
        0.64,
    ),
    Hit(
        3,
        Chunk(
            "Voice notes/2026-12-17 0912.md",
            "Voice note",
            "2026-12-17",
            "Transcript",
            "Transcript",
            "00:01:10",
            "**Paul** `00:01:10`: Remember to email Jeremy about pricing.",
        ),
        0.52,
    ),
]
ASK_ANSWER = (
    "You moved the Pro plan to £8 a month [1]. Annual stays at £80 [1]. "
    "Jeremy wanted a free tier for students, and you parked it until January [2]."
)


@dataclass
class FakeAsker:
    notes: int = 312
    problem: AskError | None = None
    hits: list[Hit] = field(default_factory=lambda: list(ASK_HITS))
    text: str = ASK_ANSWER
    gate: threading.Event | None = None
    """Set: the answer waits for it, so a test can see the thinking state."""
    reading: tuple[int, int] | None = None
    """Set: the refresh reports this progress and then waits for `gate`."""
    asked: list[str] = field(default_factory=list)
    opened: list[Hit] = field(default_factory=list)

    def check(self) -> None:
        if self.problem is not None:
            raise self.problem

    def refresh(self, progress: Callable[[int, int], None]) -> int:
        if self.reading is not None and self.gate is not None:
            progress(*self.reading)
            self.gate.wait(30)
        return self.notes

    def search(self, question: str) -> list[Hit]:
        self.asked.append(question)
        return list(self.hits)

    def answer(self, question: str, hits: list[Hit], on_text: Callable[[str], object], today: date) -> Answer:
        if self.gate is not None:
            self.gate.wait(30)
        for word in self.text.split(" "):
            on_text(word + " ")
        sources = cited(self.text, hits)
        return Answer(self.text, [Source(hit, quote(hit, question, self.text)) for hit in sources])

    def open_in_obsidian(self, hit: Hit) -> None:
        self.opened.append(hit)


@dataclass
class FakeBackend:
    root: Path
    user_name: str = "Paul"
    require_consent: bool = True
    theme: str = "catppuccin-mocha"
    mascot: config.MascotConfig = field(default_factory=config.MascotConfig)
    live: LiveStatus = field(default_factory=lambda: LiveStatus("on", "parakeet-tdt-0.6b-v3"))
    start_error: str | None = None
    start_warnings: list[str] = field(default_factory=list)
    started: list[tuple[Mode, Consent | None]] = field(default_factory=list)
    recording: FakeRecording | None = None
    wrap: FakeWrapUp | None = None
    models: FakeModels = field(default_factory=FakeModels)
    checks: list[Check] = field(default_factory=lambda: list(OK_CHECKS))
    rows: list[SessionRow] = field(default_factory=list)
    expired: Expired = Expired(0, 0)
    deleted: list[Path] = field(default_factory=list)
    scrubbed: list[Path] = field(default_factory=list)
    expired_transcripts: Expired = Expired(0, 0)
    asker: FakeAsker = field(default_factory=FakeAsker)

    def __post_init__(self) -> None:
        self.rows = list(self.rows)

    editor: FakeEditor = field(default_factory=FakeEditor)

    def doctor(self) -> list[Check]:
        return self.checks

    def sessions(self) -> list[SessionRow]:
        return list(self.rows)

    def delete_audio(self, path: Path) -> int:
        self.deleted.append(path)
        index = next(i for i, r in enumerate(self.rows) if r.path == path)
        row = self.rows[index]
        self.rows[index] = replace(row, audio_size=0, audio_deleted=True)
        return row.audio_size

    def delete_transcript(self, path: Path) -> int:
        self.scrubbed.append(path)
        index = next(i for i, r in enumerate(self.rows) if r.path == path)
        row = self.rows[index]
        self.rows[index] = replace(row, state="scrubbed", transcript_size=0, words=0)
        return row.transcript_size

    def expire_audio(self) -> Expired:
        return self.expired

    def expire_transcripts(self) -> Expired:
        return self.expired_transcripts

    def ask(self) -> FakeAsker:
        return self.asker

    def live_status(self) -> LiveStatus:
        return self.live

    def start(self, mode: Mode, consent: Consent | None) -> tuple[FakeRecording, list[str]]:
        if self.start_error:
            raise RuntimeError(self.start_error)
        self.started.append((mode, consent))
        live = self.live
        self.recording = FakeRecording(self.root / "2026-12-14_093000", mode == "voice_note", live)
        return self.recording, self.start_warnings

    def wrap_up(self, path: Path) -> FakeWrapUp:
        if self.wrap is None:
            self.wrap = FakeWrapUp(path, voice_note=self.recording is not None and self.recording.voice_note)
        return self.wrap
