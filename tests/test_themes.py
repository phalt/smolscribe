from pathlib import Path

import pytest

from smolscribe import config
from smolscribe.settings import Settings

EXAMPLE = Path(__file__).parents[1] / "docs/examples/gruvbox.toml"


def write(folder: Path, name: str, text: str) -> Path:
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def test_no_folder_gives_the_built_in_themes(tmp_path: Path):
    assert config.load_themes(tmp_path / "themes") == (config.THEMES, {})


def test_the_settings_read_the_themes_folder_next_to_the_config(tmp_path: Path):
    (tmp_path / "themes").mkdir()
    write(tmp_path / "themes", "mine.toml", "")
    themes, errors = Settings(config_dir=tmp_path).themes()
    assert list(themes) == [*config.THEMES, "mine"]
    assert errors == {}


def test_a_theme_takes_what_it_does_not_set_from_its_base(tmp_path: Path):
    write(tmp_path, "paper.toml", 'base = "catppuccin-latte"\naccent = "#005F87"\n')
    paper = config.load_themes(tmp_path)[0]["paper"]
    latte = config.THEMES["catppuccin-latte"]
    assert (paper.label, paper.accent) == ("paper", "#005F87")
    assert (paper.background, paper.people, paper.dark) == (latte.background, latte.people, False)


def test_the_example_in_the_docs_sets_every_colour(tmp_path: Path):
    write(tmp_path, "gruvbox.toml", EXAMPLE.read_text(encoding="utf-8"))
    themes, errors = config.load_themes(tmp_path)
    assert errors == {}
    mocha = vars(config.THEMES["catppuccin-mocha"])
    same = {key for key, value in vars(themes["gruvbox"]).items() if value == mocha[key]}
    assert same == {"dark"}


def test_two_themes_with_one_label_stay_apart(tmp_path: Path):
    write(tmp_path, "mine.toml", 'label = "Tokyo Night"')
    assert config.load_themes(tmp_path)[0]["mine"].label == "Tokyo Night (mine)"


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("bad.toml", 'accent = "purple"', "'accent' must be a colour such as '#cba6f7', got 'purple'"),
        ("bad.toml", 'accent = "#fff"', "'accent' must be a colour"),
        ("bad.toml", "accent = 5", "'accent' must be a string, got int"),
        ("bad.toml", 'acent = "#ffffff"', "unknown keys: acent"),
        ("bad.toml", 'base = "neon"', "'base' must be one of catppuccin-mocha"),
        ("bad.toml", "people = []", "'people' must have at least one colour"),
        ("bad.toml", 'people = ["#ffffff", "red"]', "'people' must be a colour"),
        ("bad.toml", 'dark = "yes"', "'dark' must be true or false"),
        ("bad.toml", "accent = ", "cannot read the theme"),
        ("classic.toml", "", "'classic' is a built-in theme"),
        ("my theme.toml", "", "the file name must have only letters"),
    ],
)
def test_a_bad_file_gives_an_error_and_the_other_themes_still_load(tmp_path: Path, name: str, text: str, message: str):
    path = write(tmp_path, name, text)
    write(tmp_path, "good.toml", "")
    themes, errors = config.load_themes(tmp_path)
    assert list(themes) == [*config.THEMES, "good"]
    assert list(errors) == [path.stem]
    assert str(errors[path.stem]).startswith(f"{path}: ") and message in str(errors[path.stem])


def test_a_file_that_is_not_text_gives_an_error(tmp_path: Path):
    (tmp_path / "bad.toml").write_bytes(b"\xff\xfe")
    assert "cannot read the theme" in str(config.load_themes(tmp_path)[1]["bad"])
