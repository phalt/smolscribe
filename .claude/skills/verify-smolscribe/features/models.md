# Models screen

Press `s` on the start screen. Keys: `Enter` uses the highlighted model and downloads it first, `d` deletes a model
on disk that is not in use, `Esc` goes back.

- The list has the models of every backend that runs on this computer, the backend in use first (D60). On Linux:
  `parakeet-tdt-0.6b-v3-onnx`, `nemotron-3.5-streaming`, `Speaker voices`. On a Mac: the four MLX Parakeet models,
  then `nemotron-3.5-streaming`, then `Speaker voices`.
- `◆` marks the model in the config. `✓` marks a model in the Hugging Face cache of the copied home.
- `Enter` on a model of another backend saves both `asr.backend` and `asr.model`. Check `config.toml` in the
  copied home. `test_models_screen_switches_to_the_nemotron_backend` does this with a fake cached model.
- A long model name ends in `…` in its column.
- Live text with Nemotron needs audio: `make test-linux` records a call with each backend on Linux. On a Mac, see
  the Mac steps in the PR.
