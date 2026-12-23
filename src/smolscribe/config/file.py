import os
from dataclasses import replace
from datetime import datetime
from importlib import resources
from pathlib import Path

import tomlkit
from tomlkit.items import InlineTable, Item, Table
from tomlkit.toml_document import TOMLDocument

from smolscribe import platform
from smolscribe.config.schema import Config, General, config_to_data, parse_config
from smolscribe.store.fields import FormatError
from smolscribe.writers.folder import folder_error

CONFIG_NAME = "config.toml"
BACKUP_PREFIX = f"{CONFIG_NAME}.bak-"
BACKUPS_KEPT = 5
SHIPPED_TEMPLATES = resources.files("smolscribe.render").joinpath("templates")
TEMPLATE_SUFFIXES = (".j2", ".md")
INLINE = {("dictionary", "replace")}
VAULT_ENV = "SMOLSCRIBE_VAULT"


def default_dir() -> Path:
    return Path("~/.config/smolscribe").expanduser()


def templates_dir(general: General, config_dir: Path | None = None) -> Path:
    path = Path(general.templates_dir).expanduser()
    return path if path.is_absolute() else (config_dir or default_dir()) / path


def defaults_text() -> str:
    text = resources.files("smolscribe.config").joinpath("defaults.toml").read_text(encoding="utf-8")
    here = platform.config_profile()
    if here is platform.MAC:
        return text
    document = tomlkit.parse(text)
    asr = document["asr"]
    assert isinstance(asr, Table)
    asr["backend"], asr["model"] = here.backend, here.default_model
    return tomlkit.dumps(document)


def vault_override() -> str | None:
    return os.environ.get(VAULT_ENV) or None


def load(config_dir: Path | None = None) -> Config:
    """A missing file gives the shipped defaults. Raises FormatError with the file, the key and the reason."""
    config_dir = config_dir or default_dir()
    path = config_dir / CONFIG_NAME
    if path.is_file():
        config = parse_config(path.read_text(encoding="utf-8"), str(path))
        check_templates(config, config_dir, str(path))
    else:
        config = parse_config(defaults_text(), "smolscribe defaults")
        check_templates(config, config_dir, "smolscribe defaults")
    if vault := vault_override():
        config = replace(config, general=replace(config.general, vault=vault))
    return config


def save(config: Config, config_dir: Path | None = None, *, now: datetime | None = None) -> Path | None:
    """Changes only the values that differ, so comments stay. Copies the old file to a backup first and keeps the
    last 5 backups. Returns the backup path, or None when there was no file.
    """
    config_dir = config_dir or default_dir()
    path = config_dir / CONFIG_NAME
    document = tomlkit.parse(path.read_text(encoding="utf-8") if path.is_file() else defaults_text())
    data = config_to_data(config)
    if config.general.vault == vault_override():
        _keep_file_vault(data, document)
    _sync(document, data, ())
    text = tomlkit.dumps(document)
    check_templates(parse_config(text, str(path)), config_dir, str(path))

    config_dir.mkdir(parents=True, exist_ok=True)
    backup = _backup(path, now or datetime.now()) if path.is_file() else None
    _write_atomic(path, text)
    for old in backups(config_dir)[:-BACKUPS_KEPT]:
        old.unlink()
    return backup


def backups(config_dir: Path | None = None) -> list[Path]:
    """Oldest first."""
    return sorted((config_dir or default_dir()).glob(f"{BACKUP_PREFIX}*"))


def template_exists(name: str, folder: Path) -> bool:
    return (folder / name).is_file() or SHIPPED_TEMPLATES.joinpath(name).is_file()


def template_names(folder: Path) -> list[str]:
    names = {p.name for p in user_templates(folder)}
    names |= {t.name for t in SHIPPED_TEMPLATES.iterdir() if t.name.endswith(".j2")}
    return sorted(names)


def user_templates(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix in TEMPLATE_SUFFIXES and p.is_file())


def check_templates(config: Config, config_dir: Path | None, source: str) -> None:
    folder = templates_dir(config.general, config_dir)
    for profile in config.profiles.values():
        if not template_exists(profile.template, folder):
            raise FormatError(
                f"{source} [profiles.{profile.name}]",
                f"'template' {profile.template!r} is not in {folder} or in the shipped templates",
            )
        if error := folder_error(profile.folder):
            raise FormatError(f"{source} [profiles.{profile.name}]", f"'folder' {error}")
    if error := folder_error(config.general.default_folder):
        raise FormatError(f"{source} [general]", f"'default_folder' {error}")


def _keep_file_vault(data: dict[str, object], document: TOMLDocument) -> None:
    general, saved = data["general"], document["general"]
    assert isinstance(general, dict) and isinstance(saved, Table)
    general["vault"] = _plain(saved["vault"])


def _sync(container: TOMLDocument | Table, data: dict[str, object], at: tuple[str, ...]) -> None:
    for key in [k for k in container if k not in data]:
        del container[key]
    for key, value in data.items():
        here = (*at, key)
        current = container.get(key)
        if isinstance(value, dict) and here not in INLINE:
            if not isinstance(current, Table):
                current = tomlkit.table()
                container[key] = current
            _sync(current, value, here)
        elif current is None or _plain(current) != value:
            item = _inline(value) if isinstance(value, dict) else tomlkit.item(value)
            if isinstance(current, Item) and current.trivia.comment:
                item.comment(current.trivia.comment.lstrip("# "))
            container[key] = item


def _plain(item: object) -> object:
    return item.unwrap() if isinstance(item, Item) else item


def _inline(value: dict[str, object]) -> InlineTable:
    table = tomlkit.inline_table()
    table.update(value)
    return table


def _backup(path: Path, now: datetime) -> Path:
    backup = path.with_name(f"{BACKUP_PREFIX}{now:%Y%m%d-%H%M%S}")
    count = 1
    while backup.exists():
        count += 1
        backup = path.with_name(f"{BACKUP_PREFIX}{now:%Y%m%d-%H%M%S}-{count}")
    backup.write_bytes(path.read_bytes())
    return backup


def _write_atomic(path: Path, text: str) -> None:
    temp = path.with_name(f".{path.name}.tmp")
    with temp.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp, path)
