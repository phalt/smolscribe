import tomllib

import tomlkit

from smolscribe.model import Labels
from smolscribe.store.fields import Fields, FormatError


def labels_to_toml(labels: Labels) -> str:
    table: dict[str, object] = {"tags": list(labels.tags)}
    if labels.title is not None:
        table["title"] = labels.title
    return tomlkit.dumps(table)


def parse_labels(content: str, source: str) -> Labels:
    try:
        data = tomllib.loads(content)
    except tomllib.TOMLDecodeError as error:
        raise FormatError(source, f"not valid TOML: {error}") from error
    fields = Fields(data, source)
    labels = Labels(title=fields.opt_text("title"), tags=tuple(fields.text_list("tags")))
    fields.done()
    return labels
