import os
import sys
from pathlib import Path
from typing import Any

import pytest

from smolscribe.asr.download import DownloadError, ModelDownload, Progress

CHILD = str(Path(__file__).with_name("download_child.py"))


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "blobs").mkdir()
    return tmp_path


def start(folder: Path, mode: str) -> ModelDownload:
    return ModelDownload(mode, command=[sys.executable, CHILD, str(folder)])


def test_progress_ends_at_the_total(folder: Path):
    steps = list(start(folder, "ok").progress())
    assert steps == [Progress(0, 100), Progress(40, 100), Progress(100, 100), Progress(100, 100)]


def test_a_failed_child_raises_its_last_error_line(folder: Path):
    with pytest.raises(DownloadError, match="^no network$"):
        list(start(folder, "fail").progress())


def test_cancel_stops_the_child_and_deletes_only_its_partial_files(folder: Path):
    older = folder / "blobs" / "old.5678.incomplete"
    older.write_bytes(b"another download")
    os.utime(older, (0, 0))
    download = start(folder, "hold")
    steps = download.progress()
    assert next(steps) == Progress(0, 100)
    assert next(steps) == Progress(40, 100)
    assert next(steps) == Progress(50, 100)
    download.cancel()
    assert list(steps) == []
    assert download.cancelled
    assert sorted(p.name for p in (folder / "blobs").iterdir()) == ["old.5678.incomplete"]


def test_the_child_turns_offline_mode_off(folder: Path, monkeypatch: pytest.MonkeyPatch):
    """The app sets HF_HUB_OFFLINE=1 (D31). The child gets 0, so it can reach the Hub."""
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    script = "import os, json; print(json.dumps({'folder': os.environ['HF_HUB_OFFLINE']}))"
    download = ModelDownload("repo", command=[sys.executable, "-c", script])
    list(download.progress())
    assert download._folders == [Path("0")]


def test_the_child_reports_the_larger_of_the_received_and_written_bytes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """The shape of snapshot_download in huggingface-hub 2.7.0: one dry run, then three bars from `tqdm_class`."""
    import io
    import json
    from types import SimpleNamespace

    hub = pytest.importorskip("huggingface_hub")
    from smolscribe.asr import download

    calls = []

    def snapshot_download(repo, *, allow_patterns, dry_run=False, tqdm_class: Any = None):
        calls.append((repo, allow_patterns, dry_run))
        if dry_run:
            return [
                SimpleNamespace(file_size=10, will_download=False),
                SimpleNamespace(file_size=90, will_download=True),
            ]
        transfer = tqdm_class(desc="Downloading bytes", total=0, unit="B")
        written = tqdm_class(desc="Reconstructing (incomplete total...)", total=0, unit="B")
        files = tqdm_class(desc="Fetching 2 files", total=2)
        transfer.update(20)
        transfer.update(50)
        written.update(30)
        written.update(60)
        files.update(2)
        return str(tmp_path / "snapshot")

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(hub, "snapshot_download", snapshot_download)
    monkeypatch.setattr(download, "REPORT_EVERY_S", 0.0)
    out = io.StringIO()
    download.main("mlx-community/x", out)
    messages = [json.loads(line) for line in out.getvalue().splitlines()]
    assert messages[0]["folder"].endswith("models--mlx-community--x")
    assert messages[1:] == [
        {"total": 90},
        {"done": 20},
        {"done": 70},
        {"done": 70},
        {"done": 90},
        {"path": str(tmp_path / "snapshot")},
    ]
    assert calls == [
        ("mlx-community/x", ["config.json", "model.safetensors"], True),
        ("mlx-community/x", ["config.json", "model.safetensors"], False),
    ]
    assert os.environ["HF_HUB_OFFLINE"] == "0"
