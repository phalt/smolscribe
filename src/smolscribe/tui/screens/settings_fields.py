"""The settings screen's fields: where each value lives in the config, and how it shows."""

from dataclasses import replace

from smolscribe.config import Config

SECTIONS = {
    "general": "General",
    "capture": "Capture",
    "asr": "Transcription",
    "llm": "Summary",
    "profiles": "Profiles",
    "dictionary": "Dictionary",
    "prompt": "Prompt",
}
# Each field: the config path, the label and the kind of value. A `None` path is a heading.
FIELDS: dict[str, list[tuple[str | None, str, str]]] = {
    "general": [
        ("general.user_name", "Name", "text"),
        ("general.vault", "Vault", "text"),
        ("general.default_folder", "Default folder", "folder"),
        ("general.sessions_dir", "Sessions", "text"),
        ("general.audio_retention_days", "Delete audio after", "days"),
        ("general.ask_keep_audio", "Ask to keep audio", "flag"),
        ("general.require_consent", "Ask for consent", "flag"),
    ],
    "capture": [
        ("capture.mic_device", "Mic", "text"),
        ("capture.warn_speakers", "Speaker warning", "flag"),
    ],
    "asr": [
        ("asr.model", "Model", "asr_model"),
        (None, "Live text", ""),
        ("live.chunk_s", "Chunk", "seconds"),
        ("live.window_s", "Window", "seconds"),
    ],
    "llm": [
        ("llm.enabled", "Summary", "summary"),
        ("llm.model", "Model", "ollama"),
        ("llm.base_url", "Ollama URL", "text"),
        ("llm.num_ctx", "Context", "count"),
        ("llm.prompt_file", "Prompt file", "text"),
        ("llm.send_dictionary", "Send dictionary", "flag"),
    ],
    "dictionary": [("dictionary", "Terms", "dictionary"), ("dictionary", "Replacements", "dictionary")],
    "prompt": [("prompt", "Prompt file", "prompt")],
}
PROFILE_FIELDS = [
    ("label", "Label", "text"),
    ("template", "Template", "template"),
    ("folder", "Folder", "folder"),
    ("summary", "Summary", "flag"),
    ("write", "Write", "write"),
]


def value_at(settings: Config, key: str) -> object:
    """`key` is a config path such as `live.chunk_s` or `profiles.meeting.label`, with an optional `#label`."""
    path = key.split("#")[0]
    if path.startswith("profiles."):
        _, name, attr = path.split(".")
        return getattr(settings.profiles[name], attr)
    if "." not in path:
        return None
    section, attr = path.split(".")
    return getattr(getattr(settings, section), attr)


def with_value(settings: Config, key: str, value: object, **more: object) -> Config:
    """A copy of `settings` with the new value. `more` sets other values in the same table."""
    path = key.split("#")[0]
    if path.startswith("profiles."):
        _, name, attr = path.split(".")
        profile = replace(settings.profiles[name], **{attr: value})
        return replace(settings, profiles={**settings.profiles, name: profile})
    section, attr = path.split(".")
    table = replace(getattr(settings, section), **{attr: value}, **more)
    return replace(settings, **{section: table})


def shown(kind: str, value: object) -> tuple[str, bool]:
    """The text for a value, and True when it shows an empty value."""
    match kind:
        case "flag" | "summary":
            return ("On" if value else "Off"), False
        case "days":
            return f"{value} days", False
        case "seconds":
            return f"{value:g} s", False
        case "asr_model":
            return str(value).rsplit("/", 1)[-1], False
        case "ollama":
            return (str(value), False) if value else ("Pick a model", True)
        case "write":
            return ("Append" if value == "append" else "New note"), False
        case "folder":
            return str(value) or "/", False
    return str(value), not value
