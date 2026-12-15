from dataclasses import replace
from pathlib import Path

from smolscribe import api, config
from smolscribe.asr.catalog import CATALOG
from smolscribe.modelsetup import ModelSetup

MODELS = CATALOG["parakeet-mlx"]
V3, V2 = MODELS[0].repo, MODELS[1].repo


def test_options_mark_the_models_on_disk():
    setup = ModelSetup(config.load(), on_disk=lambda repo: repo == V2)
    assert [(m.repo, m.installed) for m in setup.options()] == [(m.repo, m.repo == V2) for m in MODELS]
    assert setup.current == V3
    assert not setup.ready()


def test_a_model_from_the_config_that_the_catalog_lacks_is_listed_last():
    settings = config.load()
    settings = replace(settings, asr=replace(settings.asr, model="me/my-parakeet"))
    options = ModelSetup(settings, on_disk=lambda repo: True).options()
    assert options[-1].repo == "me/my-parakeet"
    assert options[-1].name == "my-parakeet"
    assert options[-1].size == 0


def test_options_come_from_the_catalog_of_the_configured_backend():
    settings = config.load()
    onnx = CATALOG["onnx-parakeet"][0].repo
    settings = replace(settings, asr=replace(settings.asr, backend="onnx-parakeet", model=onnx))
    assert [m.repo for m in ModelSetup(settings, on_disk=lambda repo: False).options()] == [onnx]


def test_use_saves_the_model_to_the_config(tmp_path: Path):
    changed = []
    setup = ModelSetup(config.load(tmp_path), on_change=changed.append, config_dir=tmp_path)
    setup.use(V2)
    assert config.load(tmp_path).asr.model == V2
    assert [c.asr.model for c in changed] == [V2]
    setup.use(V2)
    assert len(changed) == 1


def test_the_recordings_backend_uses_the_new_model(home: Path):
    recordings = api.Recordings(config.load())
    recordings.models.use(V2)
    assert recordings.settings.asr.model == V2
    assert recordings.live_status().state == "off"
    assert config.load().asr.model == V2
