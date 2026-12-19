"""The Ask index (D57): chunks of the notes in the profile folders, with an Ollama embedding each.

The index is one JSON Lines file. The first line names the embedding model. Each other line is one note: its path,
mtime, SHA-256 and chunks. A refresh embeds only new and changed notes, so it can stop at any point and go on later.
"""

import hashlib
import json
import os
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from smolscribe.ask.chunks import Chunk, split_note

SAVE_EVERY = 25
"""Notes between saves. A save writes the whole file."""
BATCH = 16
"""Chunks in one `/api/embed` call."""
VERSION = 1

Embed = Callable[[list[str]], list[list[float]]]
Progress = Callable[[int, int], None]
"""Notes done and notes to embed. It can raise to stop the refresh. The notes done so far stay in the index."""

# The prompts that each embedding model expects, for a note and for a question.
_PROMPTS: dict[str, tuple[str, str]] = {
    "embeddinggemma": ("title: {title} | text: {text}", "task: search result | query: {text}"),
    "nomic-embed-text": ("search_document: {title}. {text}", "search_query: {text}"),
}
_PLAIN = ("{title}. {text}", "{text}")


@dataclass(frozen=True)
class Note:
    path: str
    mtime: float
    sha: str
    chunks: list[Chunk]
    vectors: list[list[float]]


@dataclass(frozen=True)
class Hit:
    number: int
    chunk: Chunk
    score: float


def prompts(model: str) -> tuple[str, str]:
    return _PROMPTS.get(model.split(":", 1)[0].rsplit("/", 1)[-1], _PLAIN)


class NotesIndex:
    def __init__(self, path: Path, model: str) -> None:
        self.path = path
        self.model = model
        self.notes: dict[str, Note] = self._load()
        self._matrix: tuple[np.ndarray, list[Chunk]] | None = None

    def _load(self) -> dict[str, Note]:
        """A missing or broken file, or one from another model, gives an empty index. The vault is the truth."""
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            head = json.loads(lines[0]) if lines else {}
            if head.get("model") != self.model or head.get("version") != VERSION:
                return {}
            return {note.path: note for note in map(_note, lines[1:])}
        except (OSError, ValueError, KeyError, TypeError):
            return {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps({"model": self.model, "version": VERSION})]
        lines += [json.dumps(_note_data(note), ensure_ascii=False) for note in self.notes.values()]
        temp = self.path.with_suffix(".tmp")
        temp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(temp, self.path)

    def refresh(self, vault: Path, folders: list[str], embed: Embed, progress: Progress) -> None:
        """Reads the notes under `folders` in `vault`. It saves also when `progress` or `embed` raises, so a stop
        keeps the work.
        """
        found = dict(_markdown(vault, folders))
        gone = set(self.notes) - set(found)
        for path in gone:
            del self.notes[path]
        changed = [(path, file) for path, file in found.items() if self._changed(path, file)]
        self._matrix = None
        try:
            self._embed(changed, embed, progress)
        finally:
            if gone or changed:
                self.save()

    def _embed(self, changed: list[tuple[str, Path]], embed: Embed, progress: Progress) -> None:
        prompt = prompts(self.model)[0]
        for done, (path, file) in enumerate(changed):
            progress(done, len(changed))
            if done and done % SAVE_EVERY == 0:
                self.save()
            content = file.read_text(encoding="utf-8", errors="replace")
            sha = hashlib.sha256(content.encode()).hexdigest()
            old = self.notes.get(path)
            if old is not None and old.sha == sha:
                note = Note(path, file.stat().st_mtime, sha, old.chunks, old.vectors)
            else:
                chunks = split_note(path, content)
                texts = [prompt.format(title=c.title, text=f"{c.heading}\n{c.text}") for c in chunks]
                vectors = [v for start in range(0, len(texts), BATCH) for v in embed(texts[start : start + BATCH])]
                note = Note(path, file.stat().st_mtime, sha, chunks, vectors)
            self.notes[path] = note
        progress(len(changed), len(changed))

    def _changed(self, path: str, file: Path) -> bool:
        note = self.notes.get(path)
        return note is None or note.mtime != file.stat().st_mtime

    def search(self, question: list[float], limit: int) -> list[Hit]:
        if self._matrix is None:
            chunks = [c for note in self.notes.values() for c in note.chunks]
            vectors = [v for note in self.notes.values() for v in note.vectors]
            self._matrix = (_unit(np.array(vectors, dtype=np.float32)) if vectors else np.zeros((0, 0)), chunks)
        matrix, chunks = self._matrix
        if not chunks:
            return []
        scores = matrix @ _unit(np.array([question], dtype=np.float32))[0]
        best = np.argsort(-scores)[:limit]
        return [Hit(n, chunks[i], float(scores[i])) for n, i in enumerate(best, 1)]


def ask_folders(vault_folders: list[str]) -> list[str]:
    """The fixed part of each folder pattern, before the first placeholder: `Meetings/{{ date }}` gives
    `Meetings`. A folder inside another one in the list goes, so no note is read twice. `""` is the whole vault.
    """
    fixed = sorted(
        {
            pattern.split("{", 1)[0].rsplit("/", 1)[0].strip("/") if "{" in pattern else pattern.strip("/")
            for pattern in vault_folders
        }
    )
    return [f for f in fixed if not any(f != o and (o == "" or f.startswith(f"{o}/")) for o in fixed)]


def _markdown(vault: Path, folders: list[str]) -> Iterator[tuple[str, Path]]:
    for folder in folders:
        root = vault / folder
        for here, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(files):
                if name.endswith(".md") and not name.startswith("."):
                    file = Path(here, name)
                    yield file.relative_to(vault).as_posix(), file


def _unit(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def _note(line: str) -> Note:
    data = json.loads(line)
    chunks = [Chunk(**{k: v for k, v in c.items() if k != "vector"}) for c in data["chunks"]]
    vectors = [c["vector"] for c in data["chunks"]]
    return Note(data["path"], data["mtime"], data["sha"], chunks, vectors)


def _note_data(note: Note) -> dict[str, object]:
    chunks = [{**asdict(c), "vector": [round(x, 5) for x in v]} for c, v in zip(note.chunks, note.vectors, strict=True)]
    return {"path": note.path, "mtime": note.mtime, "sha": note.sha, "chunks": chunks}
