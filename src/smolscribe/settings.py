"""What the settings, dictionary and prompt screens read and save (P14)."""

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smolscribe import config
from smolscribe import templates as note_templates
from smolscribe.asr.dictionary import Dictionary
from smolscribe.capture.base import input_devices
from smolscribe.finds import found_items
from smolscribe.store.session import list_sessions
from smolscribe.summary.base import SummaryError
from smolscribe.summary.ollama import list_models
from smolscribe.summary.prompt import SHIPPED_PROMPT, build_prompt, prompt_path

MAX_FOLDERS = 2000


@dataclass
class Settings:
    on_change: Callable[[config.Config], None] | None = None
    config_dir: Path | None = None
    models: Callable[[str], list[str]] = list_models
    inputs: Callable[[], list[str]] = input_devices

    def load(self) -> config.Config:
        settings = config.load(self.config_dir)
        if self.on_change is not None:
            self.on_change(settings)
        return settings

    def save(self, settings: config.Config) -> None:
        config.save(settings, self.config_dir)
        if self.on_change is not None:
            self.on_change(settings)

    def templates(self, settings: config.Config) -> list[str]:
        return config.template_names(config.templates_dir(settings.general, self.config_dir))

    def config_folder(self) -> Path:
        return self.config_dir or config.default_dir()

    def themes(self) -> tuple[dict[str, config.Palette], dict[str, config.FormatError]]:
        return config.load_themes(self.config_folder() / "themes")

    def template_list(self, settings: config.Config) -> list[tuple[str, bool]]:
        return note_templates.template_list(settings, self.config_dir)

    def render_template(self, settings: config.Config, name: str, *, append: bool) -> str:
        return note_templates.render_preview(name, append=append, settings=settings, config_dir=self.config_dir)

    def write_template(self, settings: config.Config, name: str, folder: str, *, append: bool) -> Path:
        out = settings.general.vault_path / folder
        path = note_templates.preview(name, out, append=append, settings=settings, config_dir=self.config_dir)
        return path.relative_to(settings.general.vault_path)

    def seed_templates(self, folder: str) -> tuple[note_templates.Seeded, config.Config]:
        path = Path(folder).expanduser()
        seeded = note_templates.seed(path if path.is_absolute() else self.config_folder() / path, self.config_dir)
        return seeded, self.load()

    def folders(self, settings: config.Config) -> list[str]:
        return vault_folders(settings.general.vault_path)

    def found_items(self, settings: config.Config) -> list[str]:
        return found_items(settings.general.sessions_path)

    def mics(self) -> list[str]:
        try:
            found = self.inputs()
        except (OSError, ValueError):
            found = []
        return found

    def ollama_models(self, settings: config.Config) -> list[str]:
        try:
            return self.models(settings.llm.base_url)
        except SummaryError as error:
            raise RuntimeError(str(error)) from error

    def test_sentence(self, replace: Mapping[str, str], text: str) -> list[tuple[str, bool]]:
        return Dictionary(replace=replace).spans(text)

    def one_word_sources(self, replace: Mapping[str, str]) -> list[str]:
        return Dictionary(replace=replace).one_word_sources()

    def prompt_file(self, settings: config.Config) -> Path:
        return prompt_path(settings.llm, self.config_dir)

    def prompt(self, settings: config.Config) -> str:
        path = self.prompt_file(settings)
        return path.read_text(encoding="utf-8") if path.is_file() else SHIPPED_PROMPT.read_text(encoding="utf-8")

    def save_prompt(self, settings: config.Config, text: str, *, now: datetime | None = None) -> Path | None:
        """Returns the backup path, or None when no old file existed."""
        path = self.prompt_file(settings)
        path.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        if path.is_file():
            backup = path.with_name(f"{path.name}.bak-{(now or datetime.now()):%Y%m%d-%H%M%S}")
            backup.write_bytes(path.read_bytes())
        temp = path.with_name(f".{path.name}.tmp")
        temp.write_text(text, encoding="utf-8")
        os.replace(temp, path)
        return backup

    def preview(self, settings: config.Config, text: str) -> tuple[str, str] | None:
        session = next(
            (s for s in reversed(list_sessions(settings.general.sessions_path)) if s.transcript_path.is_file()), None
        )
        if session is None:
            return None
        meta = session.read_meta()
        profile = settings.profiles.get(meta.session.profile or "")
        dictionary = settings.dictionary
        prompt = build_prompt(
            session,
            instructions=text,
            user_name=settings.general.user_name,
            profile_label=profile.label if profile else meta.session.profile or "Meeting",
            terms=[*dictionary.terms, *dictionary.replace.values()] if settings.llm.send_dictionary else [],
        )
        return meta.session.title or session.path.name, prompt.user


def vault_folders(vault: Path) -> list[str]:
    found: list[str] = []
    for root, dirs, _ in os.walk(vault):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        found += [Path(root, d).relative_to(vault).as_posix() for d in dirs]
        if len(found) >= MAX_FOLDERS:
            break
    return sorted(found[:MAX_FOLDERS])
