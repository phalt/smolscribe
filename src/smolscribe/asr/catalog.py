"""The models that the model setup screen offers (D18, D35). Sizes are the two files smolscribe downloads,
`config.json` and `model.safetensors`, from a dry run against the Hub on 2026-12-14. The screen does not ask the Hub,
so opening it sends nothing.
"""

from smolscribe.model import AsrModel

MODELS: tuple[AsrModel, ...] = (
    AsrModel("mlx-community/parakeet-tdt-0.6b-v3", 2_508_532_829, "25 languages"),
    AsrModel("mlx-community/parakeet-tdt-0.6b-v2", 2_471_596_080, "English"),
    AsrModel("mlx-community/parakeet-tdt-1.1b", 4_282_297_109, "English"),
    AsrModel("mlx-community/parakeet-tdt_ctc-110m", 458_690_629, "English"),
)
