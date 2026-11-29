"""Sprite draws pixel art as block characters, two colors per cell."""

import random

import pytest
from helpers import pixels

from tui_z import Sprite
from tui_z.components.sprite import MODES, paint, parse_art

PAL = {"R": "#ff0000", "G": "#00ff00"}


def padded(art: str, across: int, down: int) -> list[str]:
    rows = parse_art(art)
    width = -(-len(rows[0]) // across) * across
    rows = [r.ljust(width, ".") for r in rows]
    return rows + ["." * width] * (-len(rows) % down)


def two_color_art(colors: str, seed: int) -> str:
    """12 rows (a whole number of cells in every mode) x 6 columns, two colors."""
    rng = random.Random(seed)
    return "\n".join("".join(rng.choice(colors) for _ in range(6)) for _ in range(12))


TWO_COLOR = [two_color_art(c, i) for i, c in enumerate(["RG", "R.", "G.", "RG"])]
CASES = [(art, mode) for mode in MODES for art in [*TWO_COLOR, "RRR\nRRR", "R"]]
CASES += [(art, "half") for art in ["RG\nGR", "R.\n.G", "..\nRR\nG."]]  # 3 colors per cell once padded


@pytest.mark.parametrize(("art", "mode"), CASES)
def test_two_color_art_renders_every_pixel(art, mode):
    across, down, _ = MODES[mode]
    sprite = Sprite(art, PAL, mode=mode)
    assert pixels(sprite.render(), PAL, mode) == padded(art, across, down)
    assert sprite.cell_size == (-(-len(parse_art(art)[0]) // across), -(-len(parse_art(art)) // down))


def test_glyph_tables_match_unicode():
    import unicodedata
    if unicodedata.unidata_version < "16":
        pytest.skip("needs Unicode 16 names")
    for across, down, glyphs in MODES.values():
        assert sorted(glyphs) == list(range(1 << across * down))
        for bits, glyph in glyphs.items():
            label = unicodedata.name(glyph, "")
            if label.startswith(("BLOCK SEXTANT-", "BLOCK OCTANT-")):
                assert label.split("-")[1] == "".join(str(i + 1) for i in range(across * down) if bits >> i & 1)


def test_clashing_cells_are_reported_and_approximated():
    pal = {"R": "#ff0000", "r": "#ee0000", "G": "#00ff00"}
    sprite = Sprite("RG\nrR\nRR\nRR", pal, mode="octant")  # three colors in one cell
    assert sprite.clashes() == [(0, 0)]
    assert pixels(sprite.render(), {"R": "#ff0000", "G": "#00ff00"}, "octant") == ["RG", "RR", "RR", "RR"]
    assert Sprite("RG\nrR", pal).clashes() == []  # half-blocks never clash


def test_clash_with_transparent_keeps_opaque_pixels_opaque():
    pal = {"R": "#ff0000", "G": "#00ff00"}
    sprite = Sprite("..\n..\nRR\n.G", pal, mode="octant")  # transparent, red and one green pixel
    assert sprite.clashes() == [(0, 0)]
    assert pixels(sprite.render(), pal, "octant") == ["..", "..", "RR", ".R"]


@pytest.mark.parametrize("third", ["$warning", "#zzzzzz"])
def test_clash_without_rgb_falls_back_to_the_most_common_color(third):
    pal = {"R": "$error", "G": "$success", "X": third}
    sprite = Sprite("RR\nRR\nRG\nGX", pal, mode="octant")
    assert sprite.clashes() == [(0, 0)]
    assert pixels(sprite.render(), {"R": "$error", "G": "$success"}, "octant") == ["RR", "RR", "RG", "GR"]


def test_scale_enlarges_each_pixel():
    sprite = Sprite("RG", PAL, scale=2)
    assert sprite.pixel_size == (4, 2)
    assert pixels(sprite.render(), PAL) == ["RRGG", "RRGG"]


def test_unknown_color_mode_and_bad_scale_raise():
    with pytest.raises(ValueError, match="X"):
        Sprite("RX", PAL)
    with pytest.raises(ValueError):
        Sprite("R", PAL, scale=0)
    with pytest.raises(ValueError):
        Sprite("R", PAL, mode="braille")
    with pytest.raises(ValueError, match="at least one frame"):
        Sprite([], PAL)


def test_paint_keeps_pixels_under_dots_and_clips_at_the_edges():
    assert paint("RRR\nRRR", 1, 1, "G.") == "RRR\nRGR"
    assert paint("RRR\nRRR", -1, 2, "GG\nGG") == "RRG\nRRR"


async def test_sprite_plays_on_its_timer(mount):
    looped = Sprite([("R", 0.05), ("G", 0.05)], PAL)
    finished: list[int] = []

    class Once(Sprite):
        def animation_finished(self) -> None:
            finished.append(self.frame)

    once = Once([("R", 0.05), ("G", 0.05)], PAL, loop=False)
    async with mount(looped, once, size=(20, 6)) as (app, pilot):
        seen = set()
        for _ in range(8):
            await pilot.pause(0.04)
            seen.add(looped.frame)
        assert seen == {0, 1}  # it loops
        assert once.frame == 1 and finished == [1]  # holds the last frame, says so once
        assert once._timer is None

        looped.display = False  # off screen: the timer keeps going, the frame doesn't
        await pilot.pause()
        frame = looped.frame
        await pilot.pause(0.2)
        assert looped.frame == frame

        looped.set_frames("G")  # one frame: nothing to schedule
        assert looped._timer is None and looped.frame == 0
