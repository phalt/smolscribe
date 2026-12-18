from pathlib import Path

from smolscribe.asr.cache import delete_model

V3, V2 = "mlx-community/parakeet-tdt-0.6b-v3", "mlx-community/parakeet-tdt-0.6b-v2"


def cache_model(cache: Path, repo: str, commit: str, size: int) -> Path:
    folder = cache / f"models--{repo.replace('/', '--')}"
    (folder / "blobs").mkdir(parents=True)
    (folder / "blobs" / commit).write_bytes(b"x" * size)
    (folder / "snapshots" / commit).mkdir(parents=True)
    (folder / "snapshots" / commit / "model.safetensors").symlink_to(f"../../blobs/{commit}")
    (folder / "refs").mkdir()
    (folder / "refs" / "main").write_text(commit)
    return folder


def test_delete_removes_only_that_model_and_returns_the_bytes_freed(tmp_path: Path):
    v3 = cache_model(tmp_path, V3, "a" * 40, 300)
    v2 = cache_model(tmp_path, V2, "b" * 40, 200)
    assert delete_model(V2, tmp_path) == 200
    assert not v2.exists()
    assert v3.exists()


def test_delete_of_a_model_that_is_not_cached_frees_nothing(tmp_path: Path):
    cache_model(tmp_path, V3, "a" * 40, 300)
    assert delete_model(V2, tmp_path) == 0
    assert delete_model(V2, tmp_path / "no-cache") == 0
