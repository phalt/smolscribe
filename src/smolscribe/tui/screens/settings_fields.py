"""The settings screen's fields: where each value lives in the config, and how it shows."""

from dataclasses import replace

from smolscribe.config import MASCOT_BODIES, MASCOT_COLOURS, MASCOT_ITEMS, Config

SECTIONS = {
    "general": "General",
    "capture": "Capture",
    "asr": "Transcription",
    "llm": "Summary",
    "profiles": "Profiles",
    "templates": "Templates",
    "dictionary": "Dictionary",
    "prompt": "Prompt",
    "mascot": "Mascot",
}
FIELDS: dict[str, list[tuple[str | None, str, str]]] = {
    "general": [
        ("general.user_name", "Name", "text"),
        ("general.vault", "Vault", "path"),
        ("general.default_folder", "Default folder", "folder"),
        ("general.sessions_dir", "Sessions", "path"),
        ("general.audio_retention_days", "Delete audio after", "days"),
        ("general.ask_keep_audio", "Ask to keep audio", "flag"),
        ("general.transcript_retention_days", "Delete text after", "days_off"),
        ("general.require_consent", "Ask for consent", "flag"),
        ("ui.theme", "Theme", "theme"),
    ],
    "capture": [
        ("capture.mic_device", "Mic", "mic"),
        ("capture.warn_speakers", "Speaker warning", "flag"),
    ],
    "asr": [
        ("asr.model", "Model", "asr_model"),
        ("asr.voices", "Voices", "flag"),
        (None, "Live text", ""),
        ("live.chunk_s", "Chunk", "seconds"),
        ("live.window_s", "Window", "seconds"),
    ],
    "llm": [
        ("llm.enabled", "Summary", "summary"),
        ("llm.model", "Model", "ollama"),
        ("llm.base_url", "Ollama URL", "text"),
        ("llm.num_ctx", "Context", "count"),
        ("llm.prompt_file", "Prompt file", "file"),
        ("llm.send_dictionary", "Send dictionary", "flag"),
        ("llm.title_and_tags", "Title and tags", "flag"),
        ("ask.embed_model", "Ask model", "ollama"),
    ],
    "templates": [
        ("general.templates_dir", "Folder", "path"),
        ("templates.seed", "Seed", "seed"),
        ("templates", "Templates", "templates"),
    ],
    "mascot": [
        ("mascot.body", "Mascot", "mascot_body"),
        ("mascot.colour", "Colour", "mascot_colour"),
        ("mascot.size", "Size", "mascot_size"),
        ("mascot.item", "Item", "mascot_item"),
        ("mascot.animate", "Animation", "flag"),
        ("mascot.recording", "Recording screen", "mascot_recording"),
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

HIDDEN = "???"

CHOICES: dict[str, dict[str, str]] = {
    "mascot_body": {name: name.capitalize() for name in MASCOT_BODIES},
    "mascot_colour": {name: name.capitalize() for name in MASCOT_COLOURS},
}

HELP = {
    "general.user_name": "Your name in the transcript, for the microphone.",
    "general.vault": "The folder of your Obsidian vault.",
    "general.default_folder": "The vault folder for a note when the profile gives no folder.",
    "general.sessions_dir": "The folder that keeps the audio, the notes and the transcript of each session.",
    "general.audio_retention_days": "smolscribe deletes the audio of a processed session after this number of days.",
    "general.ask_keep_audio": "On: after each session, smolscribe asks if it must keep the audio.",
    "general.transcript_retention_days": (
        "smolscribe deletes the transcript files this number of days after it writes the note. 0: Off."
    ),
    "general.require_consent": "On: smolscribe asks the consent questions before a meeting records.",
    "ui.theme": "The colours of the app. Add your own theme files in ~/.config/smolscribe/themes.",
    "capture.mic_device": "The microphone. Default is the input device that the system uses.",
    "capture.warn_speakers": "On: a warning shows when a meeting records through speakers, not headphones.",
    "asr.model": "The speech model that makes the transcript. Enter opens the Models screen.",
    "asr.voices": "On: smolscribe splits the call into voices after the transcript. Needs the Speaker voices model.",
    "live.chunk_s": "Seconds between two live text passes. Less shows text sooner and uses more GPU.",
    "live.window_s": "Seconds of audio that each live pass hears again. At least 3 times Chunk.",
    "llm.enabled": "On: smolscribe writes a summary with Ollama.",
    "llm.model": "The Ollama model for the summary. Enter lists the models in Ollama.",
    "llm.base_url": "The address of Ollama.",
    "llm.num_ctx": "The maximum prompt size in tokens. A long transcript needs more memory.",
    "llm.prompt_file": "The summary prompt. A relative path starts in ~/.config/smolscribe.",
    "llm.send_dictionary": "On: the summary prompt includes the dictionary terms, so names are spelled correctly.",
    "llm.title_and_tags": "On: Ollama suggests tags from the summary, and a title when you give none.",
    "ask.embed_model": "The Ollama embedding model that finds the notes for Ask. Ask answers with the summary model.",
    "general.templates_dir": "The folder for your note templates. A relative path starts in ~/.config/smolscribe.",
    "templates.seed": "Enter copies the included templates into Folder, then uses Folder. A file there stays as it is.",
    "templates": "Enter shows each template with a sample session.",
    "mascot.body": "The shape of Smol.",
    "mascot.colour": "The colour of Smol, in every theme.",
    "mascot.size": "The size of Smol in the corner of a screen.",
    "mascot.item": "What Smol wears. Smol finds items in your sessions.",
    "mascot.animate": "Off: Smol stays still.",
    "mascot.recording": "Full: Smol sits in the corner of the recording screen. Face: only the face in the bottom bar.",
    "dictionary": "Names that the speech model must expect, and phrases that smolscribe replaces.",
    "prompt": "The instructions that smolscribe sends to Ollama for the summary.",
    "label": "The name that smolscribe shows for this profile.",
    "template": "The template for the note. smolscribe looks in the templates folder first.",
    "folder": "The vault folder for the note.",
    "summary": "On: smolscribe writes a summary for this profile.",
    "write": "New note: one note for each session. Append: each session goes at the end of one note.",
}


def help_for(path: str) -> str:
    return HELP.get(path.rsplit(".", 1)[-1] if path.startswith("profiles.") else path, "")


def value_at(settings: Config, path: str) -> object:
    """`path` is a config path such as `live.chunk_s` or `profiles.meeting.label`."""
    if path.startswith("profiles."):
        _, name, attr = path.split(".")
        return getattr(settings.profiles[name], attr)
    if "." not in path:
        return None
    section, attr = path.split(".")
    table = getattr(settings, section, None)
    return None if table is None else getattr(table, attr)


def with_value(settings: Config, path: str, value: object, **more: object) -> Config:
    """`more` sets other values in the same table."""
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
        case "days_off":
            return ("Off" if value == 0 else f"{value} days"), False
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
        case "mic":
            return ("Default" if value == "default" else str(value)), False
        case "mascot_body" | "mascot_colour":
            return CHOICES[kind][str(value)], False
        case "mascot_item":
            return item_label(str(value)), False
        case "mascot_size":
            return str(value).capitalize(), False
        case "mascot_recording":
            return ("Full" if value else "Face"), False
    return str(value), not value


def item_label(item: str) -> str:
    return item.replace("_", " ").capitalize()


def item_choices(found: list[str]) -> dict[str, str]:
    """The items that Smol found, then `???` for each other one. The picker needs a different label for each choice,
    so the `???` labels end with spaces.
    """
    known = {item: item_label(item) for item in ("none", *found)}
    hidden = [item for item in MASCOT_ITEMS if item not in known]
    return known | {f"{HIDDEN}{n}": HIDDEN + " " * n for n in range(len(hidden))}
