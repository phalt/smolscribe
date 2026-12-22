"""Finds and deletes a model in the Hugging Face cache. It never downloads (D18), and it does not load a model
library.
"""

import os
from pathlib import Path

from smolscribe.asr.base import ModelMissingError
from smolscribe.asr.catalog import model_files, model_name, model_parts
from smolscribe.model import Check


def cached_model_dir(model: str) -> Path:
    """The snapshot folder in the Hugging Face cache."""
    # huggingface_hub reads this when it is imported (D31).
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from huggingface_hub import try_to_load_from_cache

    files = model_files(model)
    paths = [try_to_load_from_cache(model, name) for name in files]
    found = [Path(p) for p in paths if isinstance(p, str)]
    if len(found) != len(files):
        raise ModelMissingError(
            f"The ASR model {model} is not on this computer. Download it once with:\n  {download_command(model)}"
        )
    return found[0].parent


def model_on_disk(model: str) -> bool:
    try:
        for part in model_parts(model):
            cached_model_dir(part)
    except (ModelMissingError, ImportError):
        return False
    return True


def delete_model(model: str, cache_dir: Path | None = None) -> int:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from huggingface_hub import CacheNotFound, scan_cache_dir

    try:
        cache = scan_cache_dir(cache_dir)
    except CacheNotFound:
        return 0
    parts = model_parts(model)
    revisions = [
        revision.commit_hash
        for repo in cache.repos
        if repo.repo_id in parts and repo.repo_type == "model"
        for revision in repo.revisions
    ]
    if not revisions:
        return 0
    strategy = cache.delete_revisions(*revisions)
    strategy.execute()
    return strategy.expected_freed_size


def download_command(model: str) -> str:
    return " && ".join(
        f"uvx --from huggingface-hub hf download {part} {' '.join(model_files(part))}" for part in model_parts(model)
    )


def checks(model: str) -> list[Check]:
    name = model_name(model)
    if model_on_disk(model):
        return [Check("ASR model", "ok", name)]
    return [Check("ASR model", "fail", f"No model installed ({name})", download_command(model))]
