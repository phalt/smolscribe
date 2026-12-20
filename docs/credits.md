# Credits

The smolscribe code has the MIT licence. smolscribe does not ship the models. You download each model from Hugging Face. Each model has its own licence.

## Speech models

The speech models are NVIDIA Parakeet models. NVIDIA releases them under the [Creative Commons Attribution 4.0 International licence](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0).

| Model in smolscribe | Original NVIDIA model | Conversion |
|---|---|---|
| `mlx-community/parakeet-tdt-0.6b-v3` | [`nvidia/parakeet-tdt-0.6b-v3`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | MLX, by [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-0.6b-v3) |
| `mlx-community/parakeet-tdt-0.6b-v2` | [`nvidia/parakeet-tdt-0.6b-v2`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) | MLX, by [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-0.6b-v2) |
| `mlx-community/parakeet-tdt-1.1b` | [`nvidia/parakeet-tdt-1.1b`](https://huggingface.co/nvidia/parakeet-tdt-1.1b) | MLX, by [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt-1.1b) |
| `mlx-community/parakeet-tdt_ctc-110m` | [`nvidia/parakeet-tdt_ctc-110m`](https://huggingface.co/nvidia/parakeet-tdt_ctc-110m) | MLX, by [MLX Community](https://huggingface.co/mlx-community/parakeet-tdt_ctc-110m) |
| `istupakov/parakeet-tdt-0.6b-v3-onnx` | [`nvidia/parakeet-tdt-0.6b-v3`](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | ONNX, by [Ilya Stupakov](https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx) |

The conversions change only the file format. They keep the NVIDIA weights and the CC BY 4.0 licence. smolscribe does not change the models.

This paper describes the default model: [Canary-1B-v2 & Parakeet-TDT-0.6B-v3: Efficient and High-Performance Models for Multilingual ASR and AST](https://arxiv.org/abs/2509.14128) (NVIDIA, 2025).

For how smolscribe uses the model, see [Process a session](processing.md).

## Speaker voice models

The [voice split](doctor.md#speaker-voices) uses two models:

- [pyannote segmentation 3.0](https://huggingface.co/pyannote/segmentation-3.0), by Séverin Baroudi, Alexis Plaquet and Hervé Bredin. MIT licence. smolscribe downloads the ONNX copy from [`csukuangfj/sherpa-onnx-pyannote-segmentation-3-0`](https://huggingface.co/csukuangfj/sherpa-onnx-pyannote-segmentation-3-0).
- The WeSpeaker ResNet34-LM model, trained on VoxCeleb, from the [WeSpeaker](https://github.com/wenet-e2e/wespeaker) project. CC BY 4.0, the licence of the VoxCeleb data. smolscribe downloads the ONNX copy from [`csukuangfj/speaker-embedding-models`](https://huggingface.co/csukuangfj/speaker-embedding-models).

## Libraries

These libraries run the models:

- [parakeet-mlx](https://github.com/senstella/parakeet-mlx), by Senstella. Apache 2.0 licence. It runs Parakeet on a Mac. smolscribe copies its method for long audio: parts of 120 seconds that overlap by 15 seconds.
- [onnx-asr](https://github.com/istupakov/onnx-asr), by Ilya Stupakov. MIT licence. It runs Parakeet on Linux.
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), by the k2-fsa project. Apache 2.0 licence. It runs the voice split.

`pyproject.toml` lists all the libraries that smolscribe uses.
