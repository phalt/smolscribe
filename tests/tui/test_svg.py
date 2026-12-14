from tests.tui.svg import blocks_to_rects

SVG = """<style>
    .t-r1 { fill: #cba6f7 }
</style>
<clipPath id="t-line-2">
    <rect x="0" y="48.8" width="1220" height="24.65"/>
</clipPath>
<text class="t-r1" x="12.2" y="68.6" textLength="24.4" clip-path="url(#t-line-2)">▀▄</text>
<text class="t-r1" x="0" y="68.6" textLength="12.2" clip-path="url(#t-line-2)">a</text>"""


def test_blocks_become_rects() -> None:
    out = blocks_to_rects(SVG)
    assert "▀" not in out and "▄" not in out
    assert '<rect fill="#cba6f7" x="12.2" y="48.8" width="12.2" height="12.325"' in out
    assert '<rect fill="#cba6f7" x="24.4" y="61.125" width="12.2" height="12.325"' in out
    assert ">a</text>" in out
