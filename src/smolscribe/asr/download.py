"""Downloads a model in a child process with offline mode off (D18, D31, D35).

The app keeps `HF_HUB_OFFLINE=1`, and huggingface-hub reads it once, at import. So the download runs in its own
process: `python -m smolscribe.asr.download REPO`. The child writes one JSON object per line to stdout:
`{"folder": ...}` per repo, then `{"total": ...}`, then `{"done": ...}` as bytes arrive, then `{"path": ...}`. A
model with parts (D54) downloads each repo in turn, with one total. Cancel stops
the child and deletes the partial files it left.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from smolscribe.asr.catalog import model_files, model_parts

REPORT_EVERY_S = 0.2
BYTES_RECEIVED = "Downloading"
BYTES_WRITTEN = "Reconstructing"


@dataclass(frozen=True)
class Progress:
    done: int
    total: int


class DownloadError(RuntimeError):
    pass


class ModelDownload:
    """One download. Call `progress()` on a worker thread and `cancel()` from any thread."""

    def __init__(self, repo: str, command: Sequence[str] | None = None) -> None:
        self.repo = repo
        self.cancelled = False
        self._started = time.time()
        self._folders: list[Path] = []
        self._stderr = tempfile.TemporaryFile("w+", encoding="utf-8")
        env = {**os.environ, "HF_HUB_OFFLINE": "0"}
        env.pop("HF_HUB_DISABLE_PROGRESS_BARS", None)
        self._child = subprocess.Popen(
            [*(command or [sys.executable, "-m", "smolscribe.asr.download"]), repo],
            stdout=subprocess.PIPE,
            stderr=self._stderr,
            stdin=subprocess.DEVNULL,
            text=True,
            env=env,
        )

    def progress(self) -> Iterator[Progress]:
        """Ends when the model is on disk, or after a cancel. Raises DownloadError when the child fails."""
        assert self._child.stdout is not None
        total = 0
        for line in self._child.stdout:
            message = json.loads(line)
            if "folder" in message:
                self._folders.append(Path(message["folder"]))
            elif "total" in message:
                total = message["total"]
                yield Progress(0, total)
            elif "done" in message:
                yield Progress(min(message["done"], total), total)
            elif "path" in message:
                yield Progress(total, total)
        code = self._child.wait()
        if code != 0 and not self.cancelled:
            raise DownloadError(self._last_error() or f"the download stopped with exit code {code}")

    def cancel(self) -> None:
        self.cancelled = True
        if self._child.poll() is None:
            self._child.terminate()
            self._child.wait()
        self._remove_partial_files()

    def _remove_partial_files(self) -> None:
        """huggingface-hub 2.7.0 writes each file to `blobs/<etag>.<random>.incomplete` and never resumes it."""
        for folder in self._folders:
            for path in (folder / "blobs").glob("*.incomplete"):
                if path.stat().st_mtime >= self._started:
                    path.unlink(missing_ok=True)

    def _last_error(self) -> str:
        self._stderr.seek(0)
        lines = [line.strip() for line in self._stderr.read().splitlines() if line.strip()]
        return _message(lines[-1]) if lines else ""


def _message(traceback_line: str) -> str:
    """ "huggingface_hub.errors.DryRunError: no network" gives "no network"."""
    return traceback_line.partition(": ")[2] or traceback_line


def _report(out: IO[str], **message: object) -> None:
    out.write(json.dumps(message) + "\n")
    out.flush()


def main(repo: str, out: IO[str] = sys.stdout) -> None:
    os.environ["HF_HUB_OFFLINE"] = "0"
    from huggingface_hub import constants, snapshot_download
    from huggingface_hub.file_download import repo_folder_name
    from huggingface_hub.utils import tqdm

    parts = model_parts(repo)
    for part in parts:
        _report(out, folder=str(Path(constants.HF_HUB_CACHE) / repo_folder_name(repo_id=part, repo_type="model")))
    sizes = []
    for part in parts:
        plan = snapshot_download(part, allow_patterns=list(model_files(part)), dry_run=True)
        sizes.append(sum(info.file_size or 0 for info in plan if info.will_download))
    _report(out, total=sum(sizes))

    sink = open(os.devnull, "w")  # noqa: SIM115 (the bars write to it until the child exits)
    seen = {BYTES_RECEIVED: 0, BYTES_WRITTEN: 0}
    sent = [0.0]
    before = [0]

    class Bytes(tqdm):
        """snapshot_download makes three bars from `tqdm_class`: bytes received, bytes written, and files. Xet writes
        in large blocks, so the written bar can stay at 0 for most of a small model on a slow link (D35).
        """

        def __init__(self, *args, **kwargs) -> None:
            # snapshot_download disables the bar when stderr is not a terminal, and a disabled bar counts nothing.
            kwargs["disable"] = False
            kwargs["file"] = sink
            super().__init__(*args, **kwargs)

        def update(self, n: float | None = 1) -> bool | None:
            shown = super().update(n)
            kind = str(getattr(self, "desc", "")).split(" ", 1)[0]
            if kind in seen:
                seen[kind] = int(self.n)
                now = time.monotonic()
                if now - sent[0] >= REPORT_EVERY_S:
                    sent[0] = now
                    _report(out, done=before[0] + max(seen.values()))
            return shown

    path = ""
    for part, size in zip(parts, sizes, strict=True):
        seen.update(dict.fromkeys(seen, 0))
        path = snapshot_download(part, allow_patterns=list(model_files(part)), tqdm_class=Bytes)
        before[0] += size
    _report(out, path=path)


if __name__ == "__main__":
    main(sys.argv[1])
