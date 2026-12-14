"""Finds a model in the Hugging Face cache. It never downloads (D18), and it does not load MLX."""

import os
from pathlib import Path

from smolscribe.asr.base import ModelMissingError

MODEL_FILES = ("config.json", "model.safetensors")


def cached_model_dir(model: str) -> Path:
    """The snapshot folder in the Hugging Face cache."""
    # huggingface_hub reads this when it is imported (D31).
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from huggingface_hub import try_to_load_from_cache

    paths = [try_to_load_from_cache(model, name) for name in MODEL_FILES]
    found = [Path(p) for p in paths if isinstance(p, str)]
    if len(found) != len(MODEL_FILES):
        raise ModelMissingError(
            f"The ASR model {model} is not on this Mac. Download it once (about 2.5 GB) with:\n"
            f"  uvx --from huggingface-hub hf download {model} {' '.join(MODEL_FILES)}"
        )
    return found[0].parent


def model_on_disk(model: str) -> bool:
    try:
        cached_model_dir(model)
    except (ModelMissingError, ImportError):
        return False
    return True
