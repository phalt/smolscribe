"""Picks, downloads and deletes the ASR models (D18), and the speaker voices model (D54)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from smolscribe import config
from smolscribe.asr.cache import delete_model, model_on_disk
from smolscribe.asr.catalog import CATALOG, VOICES
from smolscribe.asr.download import ModelDownload
from smolscribe.model import AsrModel


@dataclass
class ModelSetup:
    settings: config.Config
    on_change: Callable[[config.Config], None] | None = None
    on_disk: Callable[[str], bool] = model_on_disk
    start_download: Callable[[str], ModelDownload] = ModelDownload
    remove: Callable[[str], int] = delete_model
    config_dir: Path | None = None

    @property
    def current(self) -> str:
        return self.settings.asr.model

    def ready(self) -> bool:
        return self.on_disk(self.current)

    def options(self) -> list[AsrModel]:
        known = list(CATALOG.get(self.settings.asr.backend, ()))
        if all(m.repo != self.current for m in known):
            known.append(AsrModel(self.current, 0, ""))
        return [replace(m, installed=self.on_disk(m.repo)) for m in [*known, VOICES]]

    def use(self, repo: str) -> None:
        """Saves the model to `config.toml`, with a backup of the old file. The voices model is not in the config."""
        if repo in (self.current, VOICES.repo):
            return
        self.settings = replace(self.settings, asr=replace(self.settings.asr, model=repo))
        config.save(self.settings, self.config_dir)
        if self.on_change is not None:
            self.on_change(self.settings)

    def download(self, repo: str) -> ModelDownload:
        return self.start_download(repo)

    def delete(self, repo: str) -> int:
        if repo == self.current:
            raise ValueError(f"{repo} is the model in use")
        return self.remove(repo)
