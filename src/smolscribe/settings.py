"""What the settings, dictionary and prompt screens read and save (P14)."""

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smolscribe import config
from smolscribe.asr.dictionary import Dictionary
from smolscribe.store.session import list_sessions
from smolscribe.summary.base import SummaryError
from smolscribe.summary.ollama import list_models
from smolscribe.summary.prompt import SHIPPED_PROMPT, build_prompt, prompt_path

MAX_FOLDERS = 2000


@dataclass
class Settings:
    """`on_save` gets each config that `save` writes, so the next session uses it with no restart."""

    on_save: Callable[[config.Config], None] | None = None
    config_dir: Path | None = None
    models: Callable[[str], list[str]] = list_models

    def load(self) -> config.Config:
        """Reads the file again, so a change by hand also shows. Raises FormatError."""
        settings = config.load(self.config_dir)
        if self.on_save is not None:
            self.on_save(settings)
        return settings

    def save(self, settings: config.Config) -> None:
        """Checks the config with the parser, then writes it with a backup. Raises FormatError."""
        config.save(settings, self.config_dir)
        if self.on_save is not None:
            self.on_save(settings)

    def templates(self) -> list[str]:
        return config.template_names(self.config_dir)

    def folders(self, settings: config.Config) -> list[str]:
        return vault_folders(settings.general.vault_path)

    def ollama_models(self, settings: config.Config) -> list[str]:
        """Raises RuntimeError when Ollama does not answer."""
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
        """The prompt file, or the shipped prompt when the file does not exist yet."""
        path = self.prompt_file(settings)
        return path.read_text(encoding="utf-8") if path.is_file() else SHIPPED_PROMPT.read_text(encoding="utf-8")

    def save_prompt(self, settings: config.Config, text: str, *, now: datetime | None = None) -> Path | None:
        """Writes the prompt file. Copies the old file to a backup first, and returns the backup path."""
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
        """The title of the newest session with a transcript, and the user message that the summary sends with
        the prompt `text`. None when no session has a transcript.
        """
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
    """Every folder in the vault, except hidden ones such as `.obsidian` and `.trash`, sorted by path."""
    found: list[str] = []
    for root, dirs, _ in os.walk(vault):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        found += [Path(root, d).relative_to(vault).as_posix() for d in dirs]
        if len(found) >= MAX_FOLDERS:
            break
    return sorted(found[:MAX_FOLDERS])
