import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from smolscribe import platform
from smolscribe.config.themes import DEFAULT_THEME
from smolscribe.store.fields import Fields, FormatError

CONFIG_VERSION = 1


@dataclass(frozen=True)
class General:
    user_name: str
    vault: str
    default_folder: str
    sessions_dir: str
    audio_retention_days: int
    ask_keep_audio: bool
    require_consent: bool
    templates_dir: str = "templates"
    transcript_retention_days: int = 0

    @property
    def vault_path(self) -> Path:
        return Path(self.vault).expanduser()

    @property
    def sessions_path(self) -> Path:
        return Path(self.sessions_dir).expanduser()


@dataclass(frozen=True)
class CaptureConfig:
    mic_device: str
    warn_speakers: bool


@dataclass(frozen=True)
class AsrConfig:
    backend: str
    model: str
    voices: bool = True
    """Split the call into voices after the transcript, when the speaker voices model is on disk (D54)."""


@dataclass(frozen=True)
class LiveConfig:
    """D24: every `chunk_s` seconds, transcribe the last `window_s` seconds again."""

    chunk_s: float = 2.0
    window_s: float = 12.0


@dataclass(frozen=True)
class UiConfig:
    theme: str = DEFAULT_THEME


MASCOT_BODIES = ("blob", "cat", "octopus")
MASCOT_SIZES = ("normal", "mini")
MASCOT_ITEMS = (
    "none",
    "sprout",
    "bow",
    "scarf",
    "headphones",
    "sunglasses",
    "party_hat",
    "mushroom_cap",
    "santa_hat",
    "crown",
    "wizard_hat",
)
MASCOT_COLOURS = ("mauve", "pink", "red", "peach", "yellow", "green", "teal", "blue", "lavender")


@dataclass(frozen=True)
class MascotConfig:
    body: str = MASCOT_BODIES[0]
    colour: str = MASCOT_COLOURS[0]
    size: str = MASCOT_SIZES[0]
    item: str = MASCOT_ITEMS[0]
    animate: bool = True
    recording: bool = False


@dataclass(frozen=True)
class DictionaryConfig:
    terms: tuple[str, ...] = ()
    replace: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LlmConfig:
    enabled: bool
    base_url: str
    model: str
    num_ctx: int
    prompt_file: str
    send_dictionary: bool
    title_and_tags: bool = True


@dataclass(frozen=True)
class AskConfig:
    embed_model: str = "embeddinggemma"


WriteMode = Literal["new", "append"]
WRITE_MODES: tuple[WriteMode, ...] = ("new", "append")


@dataclass(frozen=True)
class Profile:
    name: str
    label: str
    template: str
    folder: str
    summary: bool
    write: WriteMode = "new"


@dataclass(frozen=True)
class Config:
    general: General
    capture: CaptureConfig
    asr: AsrConfig
    dictionary: DictionaryConfig
    llm: LlmConfig
    profiles: dict[str, Profile]
    live: LiveConfig = field(default_factory=LiveConfig)
    ui: UiConfig = field(default_factory=UiConfig)
    mascot: MascotConfig = field(default_factory=MascotConfig)
    ask: AskConfig = field(default_factory=AskConfig)

    def profile(self, name: str) -> Profile:
        try:
            return self.profiles[name]
        except KeyError:
            raise KeyError(f"no profile {name!r}, expected one of {', '.join(self.profiles)}") from None


def parse_config(content: str, source: str) -> Config:
    try:
        data = tomllib.loads(content)
    except tomllib.TOMLDecodeError as error:
        raise FormatError(source, f"not valid TOML: {error}") from error
    root = Fields(data, source)
    version = root.count("config_version")
    if version != CONFIG_VERSION:
        raise FormatError(source, f"'config_version' must be {CONFIG_VERSION}, got {version}")
    config = Config(
        general=_general(root.table("general")),
        capture=_capture(root.table("capture")),
        asr=_asr(root.table("asr")),
        dictionary=_dictionary(root.table("dictionary")),
        llm=_llm(root.table("llm")),
        profiles=_profiles(root.table("profiles")),
        live=_live(root.opt_table("live")),
        ui=_ui(root.opt_table("ui")),
        mascot=_mascot(root.opt_table("mascot")),
        ask=_ask(root.opt_table("ask")),
    )
    root.done()
    return config


def config_to_data(config: Config) -> dict[str, object]:
    g, c, a, d, llm, live = config.general, config.capture, config.asr, config.dictionary, config.llm, config.live
    m = config.mascot
    return {
        "config_version": CONFIG_VERSION,
        "general": {
            "user_name": g.user_name,
            "vault": g.vault,
            "default_folder": g.default_folder,
            "sessions_dir": g.sessions_dir,
            "audio_retention_days": g.audio_retention_days,
            "ask_keep_audio": g.ask_keep_audio,
            "require_consent": g.require_consent,
            "templates_dir": g.templates_dir,
            "transcript_retention_days": g.transcript_retention_days,
        },
        "capture": {"mic_device": c.mic_device, "warn_speakers": c.warn_speakers},
        "asr": {"backend": a.backend, "model": a.model, "voices": a.voices},
        "dictionary": {"terms": list(d.terms), "replace": dict(d.replace)},
        "llm": {
            "enabled": llm.enabled,
            "base_url": llm.base_url,
            "model": llm.model,
            "num_ctx": llm.num_ctx,
            "prompt_file": llm.prompt_file,
            "send_dictionary": llm.send_dictionary,
            "title_and_tags": llm.title_and_tags,
        },
        "live": {"chunk_s": live.chunk_s, "window_s": live.window_s},
        "ui": {"theme": config.ui.theme},
        "ask": {"embed_model": config.ask.embed_model},
        "mascot": {
            "body": m.body,
            "colour": m.colour,
            "size": m.size,
            "item": m.item,
            "animate": m.animate,
            "recording": m.recording,
        },
        "profiles": {
            p.name: {
                "label": p.label,
                "template": p.template,
                "folder": p.folder,
                "summary": p.summary,
                "write": p.write,
            }
            for p in config.profiles.values()
        },
    }


def _general(f: Fields) -> General:
    value = General(
        user_name=_filled(f, "user_name"),
        vault=_filled(f, "vault"),
        default_folder=f.text("default_folder"),
        sessions_dir=_filled(f, "sessions_dir"),
        audio_retention_days=f.count("audio_retention_days"),
        ask_keep_audio=f.flag("ask_keep_audio"),
        require_consent=f.flag("require_consent"),
        templates_dir=_opt_filled(f, "templates_dir", "templates"),
        transcript_retention_days=f.count("transcript_retention_days", default=0),
    )
    f.done()
    return value


def _capture(f: Fields) -> CaptureConfig:
    value = CaptureConfig(mic_device=_filled(f, "mic_device"), warn_speakers=f.flag("warn_speakers"))
    f.done()
    return value


def _asr(f: Fields) -> AsrConfig:
    here = platform.config_profile()
    backend = f.text("backend")
    others = [p.machine for p in platform.PROFILES.values() if p is not here and backend in p.backends]
    if backend not in here.backends and others:
        raise FormatError(
            f.where, f"'backend' {backend!r} runs only on {', '.join(others)}. Use {here.backend!r} on {here.machine}"
        )
    value = AsrConfig(
        backend=f.choice("backend", here.backends), model=_filled(f, "model"), voices=f.flag("voices", True)
    )
    f.done()
    return value


def _dictionary(f: Fields) -> DictionaryConfig:
    value = DictionaryConfig(terms=tuple(f.text_list("terms")), replace=f.text_map("replace"))
    for source in value.replace:
        if not source.strip():
            raise FormatError(f.where, "'replace' has an empty source phrase")
    f.done()
    return value


def _ui(f: Fields | None) -> UiConfig:
    if f is None:
        return UiConfig()
    value = UiConfig(theme=_opt_filled(f, "theme", UiConfig.theme))
    f.done()
    return value


def _mascot(f: Fields | None) -> MascotConfig:
    if f is None:
        return MascotConfig()
    value = MascotConfig(
        body=f.opt_choice("body", MASCOT_BODIES, MASCOT_BODIES[0]),
        colour=f.opt_choice("colour", MASCOT_COLOURS, MASCOT_COLOURS[0]),
        size=f.opt_choice("size", MASCOT_SIZES, MASCOT_SIZES[0]),
        item=f.opt_choice("item", MASCOT_ITEMS, MASCOT_ITEMS[0]),
        animate=f.flag("animate", True),
        recording=f.flag("recording", False),
    )
    f.done()
    return value


def _ask(f: Fields | None) -> AskConfig:
    if f is None:
        return AskConfig()
    value = AskConfig(embed_model=_opt_filled(f, "embed_model", AskConfig.embed_model))
    f.done()
    return value


def _live(f: Fields | None) -> LiveConfig:
    """A config file from before P8 has no [live] table, so a missing table gives the defaults."""
    if f is None:
        return LiveConfig()
    value = LiveConfig(chunk_s=_positive(f, "chunk_s"), window_s=_positive(f, "window_s"))
    f.done()
    if value.window_s < 3 * value.chunk_s:
        raise FormatError(f.where, "'window_s' must be at least 3 times 'chunk_s', so two passes hear each word")
    return value


def _positive(f: Fields, key: str) -> float:
    value = f.number(key)
    if value <= 0:
        raise FormatError(f.where, f"{key!r} must be more than 0, got {value}")
    return value


def _llm(f: Fields) -> LlmConfig:
    value = LlmConfig(
        enabled=f.flag("enabled"),
        base_url=_filled(f, "base_url"),
        model=f.text("model"),
        num_ctx=f.count("num_ctx", positive=True),
        prompt_file=_filled(f, "prompt_file"),
        send_dictionary=f.flag("send_dictionary"),
        title_and_tags=f.flag("title_and_tags", default=True),
    )
    f.done()
    if value.enabled and not value.model:
        raise FormatError(f.where, "'model' must name an Ollama model when 'enabled' is true")
    return value


def _profiles(f: Fields) -> dict[str, Profile]:
    profiles = {name: _profile(name, table) for name, table in f.tables().items()}
    if not profiles:
        raise FormatError(f.where, "needs at least one profile")
    return profiles


def _profile(name: str, f: Fields) -> Profile:
    value = Profile(
        name=name,
        label=_filled(f, "label"),
        template=_filled(f, "template"),
        folder=f.text("folder"),
        summary=f.flag("summary"),
        write=f.opt_choice("write", WRITE_MODES, "new"),
    )
    f.done()
    return value


def _filled(f: Fields, key: str) -> str:
    value = f.text(key)
    if not value.strip():
        raise FormatError(f.where, f"{key!r} must not be empty")
    return value


def _opt_filled(f: Fields, key: str, default: str) -> str:
    return default if f.opt_text(key) is None else _filled(f, key)
