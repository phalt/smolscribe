"""The models that the model setup screen offers, per ASR backend (D18, D35, D52, D60). Sizes are the files in
`AsrModel.files`, from a dry run against the Hub (MLX on 2026-12-14, ONNX on 2026-12-15, Nemotron on 2026-12-22). The
screen does not ask the Hub, so opening it sends nothing.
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
NEMOTRON_FILES = (
    "encoder.onnx",
    "encoder.onnx.data",
    "decoder.onnx",
    "decoder.onnx.data",
    "joint.onnx",
    "joint.onnx.data",
    "vocab.txt",
)
"""The ONNX Runtime GenAI export without its VAD and tokenizer files, which smolscribe does not use (D60)."""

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
    "onnx-nemotron": (
        AsrModel(
            "onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4",
            790_454_260,
            "32 languages",
            files=NEMOTRON_FILES,
            title="nemotron-3.5-streaming",
        ),
    ),
}


VOICE_EMBEDDING = "csukuangfj/speaker-embedding-models"
VOICE_SEGMENTATION = "csukuangfj/sherpa-onnx-pyannote-segmentation-3-0"
VOICES = AsrModel(
    VOICE_EMBEDDING,
    26_530_589 + 5_992_913,
    "Any",
    files=("wespeaker_en_voxceleb_resnet34_LM.onnx",),
    kind="voices",
    also=(VOICE_SEGMENTATION,),
)
"""The voice split (D54): wespeaker ResNet34 embeddings and pyannote segmentation 3.0, for sherpa-onnx. The
embedding repo holds many models, so only the one file downloads.
"""

PART_FILES = {VOICE_SEGMENTATION: ("model.onnx",)}


def model_files(repo: str) -> tuple[str, ...]:
    if repo in PART_FILES:
        return PART_FILES[repo]
    known = (m.files for models in [*CATALOG.values(), (VOICES,)] for m in models if m.repo == repo)
    return next(known, MLX_FILES)


def model_name(repo: str) -> str:
    known = (m.name for models in CATALOG.values() for m in models if m.repo == repo)
    return next(known, repo.rsplit("/", 1)[-1])


def model_parts(repo: str) -> tuple[str, ...]:
    """The repos that download, sit on disk and delete together with `repo`."""
    return (repo, *VOICES.also) if repo == VOICES.repo else (repo,)
