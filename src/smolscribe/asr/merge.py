"""A port of `merge_longest_contiguous`, `merge_longest_common_subsequence` and `tokens_to_sentences` from
parakeet-mlx 0.8.1 (`parakeet_mlx/alignment.py`, Apache-2.0), on `Segment` tokens. parakeet-mlx compares token ids,
and this module compares token text. parakeet-mlx installs only on macOS, so the ONNX backend uses this module.
"""

from dataclasses import replace

from smolscribe.asr.base import Segment

SENTENCE_MARKS = ("!", "?", "。", "？", "！")

Pairs = list[tuple[int, int]]


def merge(before: list[Segment], chunk: list[Segment], overlap_s: float) -> list[Segment]:
    """Both lists use session-audio time, not chunk time."""
    if not before or not chunk:
        return before or chunk
    if before[-1].end <= chunk[0].start:
        return before + chunk
    overlap_a = [t for t in before if t.end > chunk[0].start - overlap_s]
    overlap_b = [t for t in chunk if t.start < before[-1].end + overlap_s]
    if len(overlap_a) < 2 or len(overlap_b) < 2:
        return _cut(before, chunk)
    pairs = _longest_run(overlap_a, overlap_b, overlap_s)
    if len(pairs) < len(overlap_a) // 2:
        pairs = _common_subsequence(overlap_a, overlap_b, overlap_s)
    if not pairs:
        return _cut(before, chunk)
    return _join(before, chunk, len(before) - len(overlap_a), pairs)


def sentences(tokens: list[Segment]) -> list[Segment]:
    found: list[Segment] = []
    current: list[Segment] = []
    for i, token in enumerate(tokens):
        current.append(token)
        last = i == len(tokens) - 1
        if any(mark in token.text for mark in SENTENCE_MARKS) or (
            "." in token.text and (last or " " in tokens[i + 1].text)
        ):
            found.append(_sentence(current))
            current = []
    if current:
        found.append(_sentence(current))
    return [s for s in found if s.text]


def _sentence(tokens: list[Segment]) -> Segment:
    tokens = sorted(tokens, key=lambda t: t.start)
    return Segment(tokens[0].start, tokens[-1].end, "".join(t.text for t in tokens).strip())


def _same(a: Segment, b: Segment, overlap_s: float) -> bool:
    return a.text == b.text and abs(a.start - b.start) < overlap_s / 2


def _cut(before: list[Segment], chunk: list[Segment]) -> list[Segment]:
    cutoff = (before[-1].end + chunk[0].start) / 2
    return [t for t in before if t.end <= cutoff] + [t for t in chunk if t.start >= cutoff]


def _longest_run(a: list[Segment], b: list[Segment], overlap_s: float) -> Pairs:
    best: Pairs = []
    for i in range(len(a)):
        for j in range(len(b)):
            run: Pairs = []
            k, m = i, j
            while k < len(a) and m < len(b) and _same(a[k], b[m], overlap_s):
                run.append((k, m))
                k, m = k + 1, m + 1
            if len(run) > len(best):
                best = run
    return best


def _common_subsequence(a: list[Segment], b: list[Segment], overlap_s: float) -> Pairs:
    table = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            if _same(a[i - 1], b[j - 1], overlap_s):
                table[i][j] = table[i - 1][j - 1] + 1
            else:
                table[i][j] = max(table[i - 1][j], table[i][j - 1])
    pairs: Pairs = []
    i, j = len(a), len(b)
    while i > 0 and j > 0:
        if _same(a[i - 1], b[j - 1], overlap_s):
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif table[i - 1][j] > table[i][j - 1]:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def _join(before: list[Segment], chunk: list[Segment], offset: int, pairs: Pairs) -> list[Segment]:
    index_a = [offset + i for i, _ in pairs]
    index_b = [j for _, j in pairs]
    result = before[: index_a[0]]
    for n, (ia, ib) in enumerate(zip(index_a, index_b, strict=True)):
        result.append(before[ia])
        if n < len(pairs) - 1:
            gap_a = before[ia + 1 : index_a[n + 1]]
            gap_b = chunk[ib + 1 : index_b[n + 1]]
            result.extend(gap_b if len(gap_b) > len(gap_a) else gap_a)
    result.extend(chunk[index_b[-1] + 1 :])
    return _monotonic(result)


def _monotonic(tokens: list[Segment]) -> list[Segment]:
    result = tokens[:1]
    for token in tokens[1:]:
        previous = result[-1]
        if token.start < previous.start:
            token = replace(token, start=previous.end, end=max(previous.end, token.end))
        result.append(token)
    return result
