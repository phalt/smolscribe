from smolscribe.asr import cache
from smolscribe.asr.base import TRANSCRIBERS
from smolscribe.asr.catalog import CATALOG, ONNX_INT8_FILES, model_files
from smolscribe.model import MLX_FILES


def test_each_model_names_its_own_files():
    assert model_files(CATALOG["onnx-parakeet"][0].repo) == ONNX_INT8_FILES
    assert model_files(CATALOG["parakeet-mlx"][0].repo) == MLX_FILES


def test_a_model_that_no_catalog_lists_gets_the_mlx_files():
    assert model_files("me/my-parakeet") == MLX_FILES


def test_the_download_command_names_the_model_files():
    repo = CATALOG["onnx-parakeet"][0].repo
    assert cache.download_command(repo).endswith(f"{repo} {' '.join(ONNX_INT8_FILES)}")


def test_every_catalog_has_a_transcriber():
    assert set(CATALOG) == set(TRANSCRIBERS)
