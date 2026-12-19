"""Ask your notes (D57): the index, the search and Smol's answer, for the TUI."""

import subprocess
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from smolscribe import config, platform
from smolscribe.ask.answer import build_prompt, cited, quote
from smolscribe.ask.index import Hit, NotesIndex, Progress, ask_folders, prompts
from smolscribe.summary.base import SummaryError, check_fits
from smolscribe.summary.ollama import OllamaSummariser, embed, list_models

SOURCES = 6
"""Chunks in the prompt. Six chunks of about 900 characters fit a small context and leave room for the answer."""
MIN_SCORE = 0.15
"""A chunk below this cosine similarity is not about the question. With none above it, Smol says so at once."""
INDEX_NAME = "notes-index.jsonl"


class AskError(RuntimeError):
    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.hint = hint


@dataclass(frozen=True)
class Source:
    hit: Hit
    quote: str


@dataclass(frozen=True)
class Answer:
    text: str
    sources: list[Source]


class Ask:
    def __init__(self, settings: config.Config) -> None:
        self.settings = settings
        self.index = NotesIndex(settings.general.sessions_path / INDEX_NAME, settings.ask.embed_model)

    @property
    def notes(self) -> int:
        return len(self.index.notes)

    def folders(self) -> list[str]:
        general = self.settings.general
        return ask_folders([p.folder or general.default_folder for p in self.settings.profiles.values()])

    def check(self) -> None:
        """Raises AskError when Ollama is not running or a model is missing. Slow: call it on a worker thread."""
        llm, model = self.settings.llm, self.settings.ask.embed_model
        if not llm.model:
            raise AskError("No Ollama model", "Settings › Summary › Model")
        try:
            names = list_models(llm.base_url)
        except SummaryError as error:
            raise AskError(str(error), "ollama serve") from error
        for wanted in (model, llm.model):
            if wanted not in names and f"{wanted}:latest" not in names:
                raise AskError(
                    "No embedding model" if wanted == model else f"No model {wanted}", f"ollama pull {wanted}"
                )

    def refresh(self, progress: Progress) -> int:
        try:
            self.index.refresh(self.settings.general.vault_path, self.folders(), self._embed, progress)
        except SummaryError as error:
            raise AskError(str(error)) from error
        return self.notes

    def search(self, question: str) -> list[Hit]:
        query = prompts(self.settings.ask.embed_model)[1].format(text=question.strip())
        try:
            hits = self.index.search(self._embed([query])[0], SOURCES)
        except SummaryError as error:
            raise AskError(str(error)) from error
        return [hit for hit in hits if hit.score >= MIN_SCORE]

    def answer(self, question: str, hits: list[Hit], on_text: Callable[[str], object], today: date) -> Answer:
        llm = self.settings.llm
        summariser = OllamaSummariser(llm.base_url, llm.model, llm.num_ctx)
        prompt = build_prompt(question, hits, today)
        try:
            check_fits(prompt, llm.num_ctx)
            text = summariser.summarise(prompt, on_text).text.strip()
        except SummaryError as error:
            raise AskError(str(error)) from error
        return Answer(text, [Source(hit, quote(hit, question, text)) for hit in cited(text, hits)])

    def open_in_obsidian(self, hit: Hit) -> None:
        vault = self.settings.general.vault_path.name
        target = hit.chunk.path.removesuffix(".md") + (f"#{hit.chunk.anchor}" if hit.chunk.anchor else "")
        url = "obsidian://open?" + urllib.parse.urlencode(
            {"vault": vault, "file": target}, quote_via=urllib.parse.quote
        )
        subprocess.Popen(
            [*platform.require_supported().url_opener, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return embed(self.settings.llm.base_url, self.settings.ask.embed_model, texts)
