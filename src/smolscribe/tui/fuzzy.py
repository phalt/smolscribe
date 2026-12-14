"""A small fuzzy match for the pickers: the letters of the query, in order, anywhere in the item."""


def score(query: str, item: str) -> int | None:
    """None when `item` does not hold every letter of `query` in order. Lower is a better match: letters close
    together, and early in the item.
    """
    query, text = query.casefold(), item.casefold()
    if not query:
        return 0
    if query in text:
        return text.index(query)
    position, first, gaps = 0, -1, 0
    for letter in query:
        found = text.find(letter, position)
        if found < 0:
            return None
        if first < 0:
            first = found
        gaps += found - position if position else 0
        position = found + 1
    return 1000 + gaps * 10 + first


def matches(query: str, items: list[str], limit: int = 50) -> list[str]:
    """The items that match, best first. Items with the same score keep their order."""
    scored = [(found, index, item) for index, item in enumerate(items) if (found := score(query, item)) is not None]
    return [item for _, _, item in sorted(scored)[:limit]]
