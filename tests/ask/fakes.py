import re
import zlib

WORD = re.compile(r"[a-z0-9]+")
DIMENSIONS = 64


def embed(texts: list[str]) -> list[list[float]]:
    """A bag of words: each word adds 1 to one dimension. Texts that share words are near each other."""
    vectors = []
    for text in texts:
        vector = [0.0] * DIMENSIONS
        for word in WORD.findall(text.casefold()):
            if len(word) > 3:
                vector[zlib.crc32(word.encode()) % DIMENSIONS] += 1.0
        vectors.append(vector)
    return vectors


def note(title: str, day: str, summary: str, *lines: tuple[str, str, str]) -> str:
    """A note in the shape of the shipped template."""
    body = [
        f'---\ntitle: "{title}"\ndate: {day}\ntime: "10:00"\nsource: smolscribe\n---\n',
        f"## Summary\n\n{summary}\n",
    ]
    body.append("## Transcript\n")
    body += [f"**{who}** `{clock}`: {text}\n" for who, clock, text in lines]
    return "\n".join(body)
