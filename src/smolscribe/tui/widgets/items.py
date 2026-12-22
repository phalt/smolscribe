"""The items that Smol can wear (D62). Only the normal size wears them: a mini body has too few pixels."""

from typing import Literal, NamedTuple

from smolscribe.tui.widgets.sprites import BODIES, HEADROOM, PAD_X, PAD_Y, Grid, eye_rows, paste


class Item(NamedTuple):
    """`y` counts from the top of the head or from the first eye row, and `x` from the left side of the body."""

    anchor: Literal["head", "eyes"]
    y: int
    x: int
    art: Grid


ITEMS: dict[str, Item] = {
    "sprout": Item("head", -3, 4, ["33..33", "333333", "..33.."]),
    "bow": Item("head", -1, 8, ["77..77", "777777", "77..77"]),
    "scarf": Item("eyes", 4, 0, ["11155111551111", ".111551115511.", "........1155..", "........1155.."]),
    "headphones": Item(
        "head",
        -1,
        -1,
        [
            ".....888888.....",
            "...88......88...",
            "..8..........8..",
            ".8............8.",
            "44............44",
            "44............44",
            "44............44",
        ],
    ),
    "sunglasses": Item("eyes", 0, 1, ["EEEEEEEEEEEE", ".E5EE..E5EE.", "..EE....EE.."]),
    "party_hat": Item("head", -4, 4, ["..22..", "..77..", ".4444.", ".7777.", "444444"]),
    "mushroom_cap": Item(
        "head", -3, 0, ["....111111....", "..1155111111..", ".111551111551.", "11111111111551", "11551111111111"]
    ),
    "santa_hat": Item("head", -4, 1, [".....111....", "...1111111..", "..11111111.5", ".1111111111.", "555555555555"]),
    "crown": Item("head", -3, 3, ["2..22..2", "22.22.22", "22122122", "22222222"]),
    "wizard_hat": Item(
        "head",
        -5,
        0,
        [
            ".......44.....",
            "......4444....",
            ".....442444...",
            "....44444244..",
            "...4424444444.",
            "44444444444444",
        ],
    ),
}
# The cat's head is two rows below its ears.
HEAD = {"blob": 0, "cat": 2, "octopus": 0}


def dress(grid: Grid, frame: str, body: str, item: str) -> Grid:
    """`grid` is a tall frame of a normal body."""
    worn = ITEMS[item]
    top = HEADROOM + PAD_Y + _shift(frame, body)
    top += HEAD[body] if worn.anchor == "head" else eye_rows(BODIES[body])[0]
    return paste(grid, worn.art, top + worn.y, PAD_X + worn.x)


def _shift(frame: str, body: str) -> int:
    """The rows that the head moves down in a frame. The octopus squashes only its legs."""
    if frame == "cheer":
        return -2
    return 1 if frame == "squash" and body != "octopus" else 0
