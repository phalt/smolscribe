#!/bin/sh
# Installs PulseAudio and the ASR models for make test-linux.
# `sh scripts/linux-test-setup.sh packages` installs only the packages. `... model` downloads only the models.
set -e

MODELS="istupakov/parakeet-tdt-0.6b-v3-onnx onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4 csukuangfj/speaker-embedding-models"
what=${1:-all}

if [ "$(uname -s)" != Linux ]; then
    echo "linux-test-setup: not Linux, nothing to do"
    exit 0
fi

if [ "$what" != model ] && ! { command -v pulseaudio && command -v paplay; } >/dev/null; then
    if [ "$(id -u)" = 0 ]; then
        sudo=""
    elif sudo -n true 2>/dev/null; then
        sudo="sudo"
    else
        echo "linux-test-setup: run: sudo apt-get install pulseaudio pulseaudio-utils" >&2
        exit 1
    fi
    $sudo apt-get update -qq
    DEBIAN_FRONTEND=noninteractive $sudo apt-get install -y -qq --no-install-recommends pulseaudio pulseaudio-utils
fi

if [ "$what" != packages ]; then
    for model in $MODELS; do
        uv run python -c "import sys; from smolscribe.asr.cache import model_on_disk; sys.exit(not model_on_disk('$model'))" ||
            uv run python -m smolscribe.asr.download "$model" > /dev/null
    done
fi
