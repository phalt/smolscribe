from tests.tui.svg import glyphs_to_shapes

SVG = """<style>
    .t-r1 { fill: #cba6f7 }
</style>
<clipPath id="t-line-2">
    <rect x="0" y="48.8" width="1220" height="24.65"/>
</clipPath>
<text class="t-r1" x="12.2" y="68.6" textLength="24.4" clip-path="url(#t-line-2)">▀▄</text>
<text class="t-r1" x="0" y="68.6" textLength="12.2" clip-path="url(#t-line-2)">a</text>"""


def test_blocks_become_rects() -> None:
    out = glyphs_to_shapes(SVG)
    assert "▀" not in out and "▄" not in out
    assert '<rect fill="#cba6f7" x="12.2" y="48.8" width="12.2" height="12.325"' in out
    assert '<rect fill="#cba6f7" x="24.4" y="61.125" width="12.2" height="12.325"' in out
    assert ">a</text>" in out


def test_left_half_block_is_half_a_cell_wide() -> None:
    out = glyphs_to_shapes(SVG.replace("▀▄", "▌▐"))
    assert '<rect fill="#cba6f7" x="12.2" y="48.8" width="6.1" height="24.65"' in out
    assert '<rect fill="#cba6f7" x="30.5" y="48.8" width="6.1" height="24.65"' in out


def test_box_lines_become_one_path() -> None:
    out = glyphs_to_shapes(SVG.replace("▀▄", "──"))
    assert "─" not in out
    assert '<path d="M12.2 61.125H24.4M24.4 61.125H36.6" stroke="#cba6f7" stroke-width="1.5" fill="none"/>' in out
