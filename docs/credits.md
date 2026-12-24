# Credits

The smolscribe code has the MIT licence. Other people made the models, and each model has its own licence. smolscribe does not include the models. You download them from Hugging Face.

## Speech models

### Parakeet

NVIDIA made the Parakeet models and releases them under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). smolscribe uses converted copies that run on Macs and on CPUs. The conversions change only the file format.

| Model in smolscribe | Original NVIDIA model | Converted by |
|---|---|---|
| `mlx-community/parakeet-tdt-0.6b-v3` | [`nvidia/parakeet-tdt-0.6b-v3`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-0.6b-v3) |
| `mlx-community/parakeet-tdt-0.6b-v2` | [`nvidia/parakeet-tdt-0.6b-v2`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) | [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-0.6b-v2) |
| `mlx-community/parakeet-tdt-1.1b` | [`nvidia/parakeet-tdt-1.1b`](https://huggingface.co/nvidia/parakeet-tdt-1.1b) | [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-1.1b) |
| `mlx-community/parakeet-tdt_ctc-110m` | [`nvidia/parakeet-tdt_ctc-110m`](https://huggingface.co/nvidia/parakeet-tdt_ctc-110m) | [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt_ctc-110m) |
| `istupakov/parakeet-tdt-0.6b-v3-onnx` | [`nvidia/parakeet-tdt-0.6b-v3`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | [Ilya Stupakov](https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx) |

NVIDIA describes the default model in [Canary-1B-v2 & Parakeet-TDT-0.6B-v3](https://arxiv.org/abs/2509.14128) (2025).

### Nemotron

NVIDIA made [`nvidia/nemotron-3.5-asr-streaming-0.6b`](https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b) and releases it under the OpenMDW 1.1 licence. smolscribe uses the conversion by ONNX Community, [`onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4`](https://huggingface.co/onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4). It has 4-bit weights, and its model card names the MIT licence.

## Voice models

The [voice split](doctor.md#speaker-voices) uses two models:

- [pyannote segmentation 3.0](https://huggingface.co/pyannote/segmentation-3.0), by Séverin Baroudi, Alexis Plaquet and Hervé Bredin. MIT. The ONNX copy is from [`csukuangfj/sherpa-onnx-pyannote-segmentation-3-0`](https://huggingface.co/csukuangfj/sherpa-onnx-pyannote-segmentation-3-0).
- ResNet34-LM from [WeSpeaker](https://github.com/wenet-e2e/wespeaker), trained on VoxCeleb. CC BY 4.0, the licence of the VoxCeleb data. The ONNX copy is from [`csukuangfj/speaker-embedding-models`](https://huggingface.co/csukuangfj/speaker-embedding-models).

## Libraries

- [parakeet-mlx](https://github.com/senstella/parakeet-mlx), by Senstella. Apache 2.0. Runs Parakeet on a Mac. smolscribe also uses its method for long audio.
- [onnx-asr](https://github.com/istupakov/onnx-asr), by Ilya Stupakov. MIT. Runs Parakeet on Linux.
- [ONNX Runtime](https://github.com/microsoft/onnxruntime), by Microsoft. MIT. Runs Nemotron. The smolscribe code for Nemotron follows [ONNX Runtime GenAI](https://github.com/microsoft/onnxruntime-genai).
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), by the k2-fsa project. Apache 2.0. Runs the voice split.

The full list of dependencies is in [`pyproject.toml`](https://github.com/phalt/smolscribe/blob/main/pyproject.toml).
