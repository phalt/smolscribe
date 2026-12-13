"""Dictionary replacement on transcript text (handoff §9.3).

The replacement map is the reliable fix for names that the ASR mishears (D2).
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import replace as with_fields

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
        if self._pattern is None:
            return text
        return self._pattern.sub(lambda match: self._target_by_group[str(match.lastgroup)], text)

    def apply(self, utterance: Utterance) -> Utterance:
        """Builds `text` from `raw`, so the result is the same on each run. A hand edit is kept."""
        if utterance.edited:
            return utterance
        return with_fields(utterance, text=self.apply_text(utterance.raw))

    def warnings(self) -> list[str]:
        """A one-word source replaces that word everywhere. "crack" to "Kraken" would also change "crack the code"."""
        return [
            f"{source!r} is one word, so every {source!r} becomes {target!r}. Use a phrase if you can."
            for source, target in self.replace.items()
            if len(source.split()) == 1
        ]


def _phrase(source: str) -> str:
    return r"\s+".join(re.escape(word) for word in source.split())
