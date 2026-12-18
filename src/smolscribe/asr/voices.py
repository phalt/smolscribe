"""Splits the call channel into voices with sherpa-onnx (D54): pyannote segmentation 3.0 finds the speech, wespeaker
embeddings group it by voice. CPU only, on macOS and Linux. It never downloads: the models come from the Hugging Face
cache, as the ASR model does (D18).
"""

import os

import sherpa_onnx

from smolscribe.asr.base import Audio, ModelMissingError, Progress, VoicePart
from smolscribe.asr.cache import cached_model_dir, download_command
from smolscribe.asr.catalog import VOICE_EMBEDDING, VOICE_SEGMENTATION, VOICES, model_files

THREADS = max(1, (os.cpu_count() or 1) - 1)
THRESHOLD = 0.9
"""Without a count of people. Higher gives fewer voices. 0.7 gave 10 to 18 voices for 3 to 5 people on real calls,
and 0.9 gave 1 to 7 (D54)."""


class VoiceSplitter:
    def __init__(self, threads: int = THREADS) -> None:
        try:
            segmentation = cached_model_dir(VOICE_SEGMENTATION) / model_files(VOICE_SEGMENTATION)[0]
            embedding = cached_model_dir(VOICE_EMBEDDING) / model_files(VOICE_EMBEDDING)[0]
        except ModelMissingError as error:
            raise ModelMissingError(
                f"The speaker voices model is not on this computer. Download it on the Models screen, or with:\n"
                f"  {download_command(VOICES.repo)}"
            ) from error
        self.threads = threads
        self._segmentation = str(segmentation)
        self._embedding = str(embedding)

    def split(self, audio: Audio, people: int | None, progress: Progress | None = None) -> list[VoicePart]:
        config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=self._segmentation),
                num_threads=self.threads,
            ),
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=self._embedding, num_threads=self.threads),
            clustering=sherpa_onnx.FastClusteringConfig(num_clusters=people or -1, threshold=THRESHOLD),
            min_duration_on=0.3,
            min_duration_off=0.5,
        )
        if not config.validate():
            raise ModelMissingError(f"sherpa-onnx cannot use the speaker voices model in {self._embedding}")
        diarizer = sherpa_onnx.OfflineSpeakerDiarization(config)
        if len(audio) < diarizer.sample_rate:
            return []

        def report(done: int, total: int) -> int:
            if progress is not None and total:
                progress(done / total)
            return 0

        result = diarizer.process(audio, callback=report).sort_by_start_time()
        return [VoicePart(r.start, r.end, r.speaker) for r in result]
