"""The models that the model setup screen offers, per ASR backend (D18, D35, D52). Sizes are the files in
`AsrModel.files`, from a dry run against the Hub (MLX on 2026-12-14, ONNX on 2026-12-15). The screen does not ask the
Hub, so opening it sends nothing.
"""

from smolscribe.model import MLX_FILES, AsrModel

ONNX_FILES = (
    "config.json",
    "encoder-model.onnx",
    "encoder-model.onnx.data",
    "decoder_joint-model.onnx",
    "vocab.txt",
)
"""Full precision. The int8 encoder drops whole sentences (L4 spike, D52)."""

CATALOG: dict[str, tuple[AsrModel, ...]] = {
    "parakeet-mlx": (
        AsrModel("mlx-community/parakeet-tdt-0.6b-v3", 2_508_532_829, "25 languages"),
        AsrModel("mlx-community/parakeet-tdt-0.6b-v2", 2_471_596_080, "English"),
        AsrModel("mlx-community/parakeet-tdt-1.1b", 4_282_297_109, "English"),
        AsrModel("mlx-community/parakeet-tdt_ctc-110m", 458_690_629, "English"),
    ),
    "onnx-parakeet": (
        AsrModel("istupakov/parakeet-tdt-0.6b-v3-onnx", 2_549_805_989, "25 languages", files=ONNX_FILES),
    ),
}


def model_files(repo: str) -> tuple[str, ...]:
    known = (m.files for models in CATALOG.values() for m in models if m.repo == repo)
    return next(known, MLX_FILES)
