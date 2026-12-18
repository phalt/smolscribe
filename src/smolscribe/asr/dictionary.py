"""Dictionary replacement on transcript text (handoff §9.3).

The replacement map is the reliable fix for names that the ASR mishears (D2).
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace as with_fields
from difflib import SequenceMatcher

from smolscribe.model import Utterance


class Dictionary:
    """`terms` go to the transcriber as bias (D3). `replace` maps a misheard phrase to the correct one.

    A match is whole words only. Spaces inside a source phrase match any run of white space. Longer sources win
    over shorter ones at the same place, and one pass makes all the replacements, so a replaced word is not
    replaced again.
    """

    def __init__(
        self, terms: Iterable[str] = (), replace: Mapping[str, str] | None = None, *, case_insensitive: bool = True
    ) -> None:
        self.terms = tuple(terms)
        self.replace = dict(replace or {})
        for source in self.replace:
            if not source.strip():
                raise ValueError("a replacement source must not be empty")
        longest_first = sorted(self.replace, key=len, reverse=True)
        self._target_by_group = {f"s{i}": self.replace[source] for i, source in enumerate(longest_first)}
        alternatives = "|".join(f"(?P<s{i}>{_phrase(source)})" for i, source in enumerate(longest_first))
        flags = re.IGNORECASE if case_insensitive else 0
        self._pattern = re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", flags) if self.replace else None

    def apply_text(self, text: str) -> str:
        return "".join(part for part, _ in self.spans(text))

    def spans(self, text: str) -> list[tuple[str, bool]]:
        """The flag is True for a part that a replacement wrote."""
        if self._pattern is None:
            return [(text, False)] if text else []
        parts: list[tuple[str, bool]] = []
        end = 0
        for match in self._pattern.finditer(text):
            if match.start() > end:
                parts.append((text[end : match.start()], False))
            parts.append((self._target_by_group[str(match.lastgroup)], True))
            end = match.end()
        if end < len(text):
            parts.append((text[end:], False))
        return parts

    def apply(self, utterance: Utterance) -> Utterance:
        """Builds `text` from `raw`, so the result is the same on each run. A hand edit is kept."""
        if utterance.edited:
            return utterance
        return with_fields(utterance, text=self.apply_text(utterance.raw))

    def warnings(self) -> list[str]:
        return [
            f"{source!r} is one word, so every {source!r} becomes {self.replace[source]!r}. Use a phrase if you can."
            for source in self.one_word_sources()
        ]

    def one_word_sources(self) -> list[str]:
        return [source for source in self.replace if len(source.split()) == 1]


MAX_SUGGESTED_WORDS = 4
_WORD = re.compile(r"[\w'’-]+")


def suggest(old: str, new: str, dictionary: Dictionary) -> list[tuple[str, str]]:
    """Replacements that a hand edit from `old` to `new` implies, as `(heard, correct)` pairs (D55).

    Each changed run of up to four words gives one pair. Added and removed words, short lower-case fixes such
    as `a` to `the`, a capital at the start of the text and pairs that `dictionary` already makes are left out.
    """
    before, after = _WORD.findall(old), _WORD.findall(new)
    known = {source.casefold() for source in dictionary.replace}
    found: list[tuple[str, str]] = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if op != "replace" or max(i2 - i1, j2 - j1) > MAX_SUGGESTED_WORDS:
            continue
        heard, correct = " ".join(before[i1:i2]), " ".join(after[j1:j2])
        if all(w.islower() and len(w) <= 3 for w in after[j1:j2]):
            continue
        if j1 == 0 and heard.casefold() == correct.casefold() and heard[1:] == correct[1:]:
            continue
        if heard.casefold() in known or dictionary.apply_text(heard) == correct:
            continue
        if (heard, correct) not in found:
            found.append((heard, correct))
    return found


def _phrase(source: str) -> str:
    return r"\s+".join(re.escape(word) for word in source.split())
