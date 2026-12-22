"""The live window engine (D24), with no model: LocalAgreement-2 over a sliding window, and lines from tokens.

Every chunk, the backend transcribes the last `window_s` seconds again. A token is final when two passes in a row
agree on it. This is the policy of ufal/whisper_streaming (Macháček et al. 2023), as proven in the P8a spike.
"""

from typing import Protocol, runtime_checkable

import numpy as np

from smolscribe.asr.base import SAMPLE_RATE, Audio, Segment
from smolscribe.model import Channel, LiveLine

SENTENCE_END = (".", "?", "!")
GAP_S = 1.0
MAX_LINE_S = 12.0
REPEAT_TOKENS = 5
EDGE_S = 0.5
"""A full window cuts into speech at its start, so a pass gives wrong or no words there (L4 spike)."""
MOVED_S = 0.3
"""A token can move this much between two passes over the same audio."""
EMPTY_PASSES = 2
"""A pass on speech can come back empty (L4 spike). The pending words wait this many passes."""
SILENCE_RMS = 10 ** (-50 / 20)
"""Below -50 dBFS, a chunk is silent and gets no pass (Paul, 2026-12-14). The tap gives exact zeros."""


@runtime_checkable
class LiveTranscriber(Protocol):
    def tokens(self, audio: Audio) -> list[Segment]:
        """Tokens of one pass, in seconds from the first sample. A token that starts a word has a leading space."""
        ...


class TokenStream(Protocol):
    def feed(self, audio: Audio) -> list[Segment]:
        """Final tokens, in seconds from the first sample fed. A token that starts a word has a leading space."""
        ...

    def end(self) -> list[Segment]:
        """The tokens of the audio that the stream still holds."""
        ...


@runtime_checkable
class StreamingTranscriber(Protocol):
    def stream(self) -> TokenStream: ...


LiveBackend = LiveTranscriber | StreamingTranscriber


class Agreement:
    """Tokens before the last final token are left out, and so is a repeat of the last few final tokens, because a
    pass can give them again with a slightly different time.
    """

    def __init__(self) -> None:
        self.final_until = 0.0
        self.pending: list[Segment] = []
        self._tail: list[str] = []

    def update(self, hypothesis: list[Segment], edge: float = 0.0) -> list[Segment]:
        fresh = [token for token in hypothesis if token.start >= max(self.final_until - 0.2, edge)]
        if edge > self.final_until:
            fresh = _drop_word_pieces(fresh)
        if fresh:
            self.pending = _in_window(self.pending, max(edge, fresh[0].start - MOVED_S))
        for k in range(min(REPEAT_TOKENS, len(self._tail), len(fresh)), 0, -1):
            if [token.text for token in fresh[:k]] == self._tail[-k:]:
                fresh = fresh[k:]
                break
        agreed = 0
        for old, new in zip(self.pending, fresh, strict=False):
            if old.text != new.text:
                break
            agreed += 1
        final, self.pending = fresh[:agreed], fresh[agreed:]
        return self._finalize(final)

    def flush(self) -> list[Segment]:
        """At the end, the last pass is all there is."""
        final, self.pending = self.pending, []
        return self._finalize(final)

    def _finalize(self, final: list[Segment]) -> list[Segment]:
        if final:
            self.final_until = final[-1].end
            self._tail = (self._tail + [token.text for token in final])[-REPEAT_TOKENS:]
        return final


class LineBuilder:
    """Makes a line at a sentence end, at a gap, or after a long run of speech. Token times are session times."""

    def __init__(self, channel: Channel) -> None:
        self.channel = channel
        self.tokens: list[Segment] = []

    def add(self, tokens: list[Segment]) -> list[LiveLine]:
        lines: list[LiveLine] = []
        for token in tokens:
            if self.tokens and token.text.startswith(" "):
                if token.start - self.tokens[-1].end > GAP_S or token.end - self.tokens[0].start > MAX_LINE_S:
                    lines += self.flush()
            self.tokens.append(token)
            if token.text.rstrip().endswith(SENTENCE_END):
                lines += self.flush()
        return lines

    def flush(self) -> list[LiveLine]:
        if not self.tokens:
            return []
        text = "".join(token.text for token in self.tokens).strip()
        line = LiveLine(self.channel, round(self.tokens[0].start, 2), round(self.tokens[-1].end, 2), text)
        self.tokens = []
        return [line] if text else []


class LiveChannel:
    """One channel's window. `origin` is the session time of the first sample."""

    def __init__(self, channel: Channel, window_s: float, origin: float) -> None:
        self.origin = origin
        self._size = round(window_s * SAMPLE_RATE)
        self._audio: Audio = np.zeros(0, dtype=np.float32)
        self._total = 0
        self._agreement = Agreement()
        self._lines = LineBuilder(channel)
        self._empty = 0
        self._stream: TokenStream | None = None
        self.passes = 0

    def add(self, chunk: Audio, backend: LiveBackend) -> list[LiveLine]:
        if isinstance(backend, StreamingTranscriber):
            return self._feed(chunk, backend)
        self._audio = np.concatenate([self._audio, chunk])[-self._size :]
        self._total += len(chunk)
        if is_silent(chunk) and not self._agreement.pending:
            return self._lines.flush()
        self.passes += 1
        start = self.origin + (self._total - len(self._audio)) / SAMPLE_RATE
        hypothesis = [Segment(start + t.start, start + t.end, t.text) for t in backend.tokens(self._audio)]
        if not hypothesis and self._agreement.pending and self._empty < EMPTY_PASSES:
            self._empty += 1
            return []
        self._empty = 0
        edge = start + EDGE_S if len(self._audio) == self._size else 0.0
        return self._lines.add(self._agreement.update(hypothesis, edge))

    def _feed(self, chunk: Audio, backend: StreamingTranscriber) -> list[LiveLine]:
        """Silence goes to the stream too, so that its times stay session times."""
        if self._stream is None:
            self._stream = backend.stream()
        self.passes += 1
        return self._lines.add(self._session_times(self._stream.feed(chunk)))

    def _session_times(self, tokens: list[Segment]) -> list[Segment]:
        return [Segment(self.origin + t.start, self.origin + t.end, t.text) for t in tokens]

    def finish(self) -> list[LiveLine]:
        if self._stream is not None:
            return self._lines.add(self._session_times(self._stream.end())) + self._lines.flush()
        return self._lines.add(self._agreement.flush()) + self._lines.flush()

    @property
    def draft(self) -> str:
        """Final words that wait for the end of their line, then the words that the next pass can change."""
        return "".join(token.text for token in [*self._lines.tokens, *self._agreement.pending]).strip()


def _in_window(pending: list[Segment], start: float) -> list[Segment]:
    return [token for token in pending if token.start >= start]


def _drop_word_pieces(tokens: list[Segment]) -> list[Segment]:
    for i, token in enumerate(tokens):
        if token.text.startswith(" "):
            return tokens[i:]
    return []


def is_silent(chunk: Audio) -> bool:
    return len(chunk) == 0 or float(np.sqrt(np.mean(np.square(chunk, dtype=np.float64)))) < SILENCE_RMS
