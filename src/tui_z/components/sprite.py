"""`Sprite`: pixel art drawn with block characters.

A terminal cell is about twice as tall as it is wide, and has two colors: the
text color and the background. `mode` picks how many pixels one cell holds:

    half      1x2 pixels  ▀▄█     square pixels, every terminal     16x16 art = 16 cols x 8 rows
    sextant   2x3 pixels  🬗🬞🬲   near-square (3:4), Unicode 13       16x16 art = 8 cols x 6 rows
    octant    2x4 pixels  octants square pixels, Unicode 16       16x16 art = 8 cols x 4 rows

Sextants and octants pack 3x and 4x the pixels into a cell, but the cell still
has only two colors: art for them should keep every 2x3 / 2x4 block to two
colors (one may be transparent). Where it doesn't, the cell uses its two most
common colors and maps the rest to the nearer of them; `clashes()` lists those
cells. Octants need a terminal that draws them (Ghostty, kitty, recent
WezTerm, or a font with Unicode 16 "Symbols for Legacy Computing Supplement").

Art is a text grid: one character per pixel, `.` (or space) is transparent,
and every other character is a key into the palette:

    HEART = '''
    .RR.RR.
    RRRRRRR
    .RRRRR.
    ..RRR..
    ...R...
    '''
    Sprite(HEART, {"R": "#e05570"})

Animate it with a list of frames, each art or `(art, seconds)`:

    Sprite([(OPEN, 3.0), (BLINK, 0.15)], palette)

Frames loop unless `loop=False`; then the last frame holds and
`animation_finished()` runs, which subclasses override to chain animations.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from textual.app import RenderResult
from textual.content import Content
from textual.geometry import Size
from textual.timer import Timer
from textual.widget import Widget

from ..core.tw import Tw

type Frame = str | tuple[str, float]
type Color = str | None  # a palette color, or None for transparent
TRANSPARENT = frozenset(". ")


# --------------------------------------------------------------------------- #
# Glyphs: a cell's pixels, numbered left to right, top to bottom, set bit i
# where pixel i is drawn in the text color.
# --------------------------------------------------------------------------- #

def _sequence(start: int, count: int, elsewhere: dict[int, str]) -> dict[int, str]:
    """Unicode encodes the block patterns in bit order, skipping the patterns
    that already had a character: those come from `elsewhere`."""
    table, code = dict(elsewhere), start
    for bits in range(count):
        if bits not in table:
            table[bits] = chr(code)
            code += 1
    return table


HALF = {0b00: " ", 0b01: "▀", 0b10: "▄", 0b11: "█"}
SEXTANT = _sequence(0x1FB00, 64, {0: " ", 0b111111: "█", 0b010101: "▌", 0b101010: "▐"})
OCTANT = _sequence(0x1CD00, 256, {
    0x00: " ", 0xFF: "█", 0x0F: "▀", 0xF0: "▄", 0x55: "▌", 0xAA: "▐",
    0x05: "▘", 0x0A: "▝", 0x50: "▖", 0xA0: "▗", 0xA5: "▚", 0x5A: "▞",
    0xF5: "▙", 0x5F: "▛", 0xAF: "▜", 0xFA: "▟",
    0x03: "\U0001FB82", 0x3F: "\U0001FB85", 0xC0: "▂", 0xFC: "▆",  # upper/lower quarters
    0x01: "\U0001CEA8", 0x02: "\U0001CEAB", 0x40: "\U0001CEA3", 0x80: "\U0001CEA0",  # corner eighths
    0x14: "\U0001FBE6", 0x28: "\U0001FBE7",  # middle quarters
})
MODES: dict[str, tuple[int, int, dict[int, str]]] = {
    # mode: (pixels across, pixels down, glyphs)
    "half": (1, 2, HALF),
    "sextant": (2, 3, SEXTANT),
    "octant": (2, 4, OCTANT),
}


def _rgb(color: str) -> tuple[int, int, int] | None:
    if len(color) == 7 and color.startswith("#"):
        try:
            return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
        except ValueError:
            return None
    return None  # a $token: no distance, frequency decides


def fit_cell(pixels: Sequence[Color]) -> tuple[int, Color, Color, bool]:
    """Two colors for one cell: (bits drawn in fg, fg, bg, clashed).

    Transparent (None) is a color here: it leaves the widget background
    showing. With more than two colors, the two most common win and every other
    pixel takes the nearer one.
    """
    counts: dict[Color, int] = {}
    for c in pixels:
        counts[c] = counts.get(c, 0) + 1
    if len(counts) == 1:
        (only,) = counts
        return (0, None, None, False) if only is None else ((1 << len(pixels)) - 1, only, None, False)
    a, b = sorted(counts, key=lambda c: -counts[c])[:2]  # stable: ties keep first-seen order
    clashed = len(counts) > 2
    if clashed:
        def nearer(c: Color) -> Color:
            if c in (a, b) or None in (a, b):
                return c if c in (a, b) else (b if a is None else a)  # opaque pixels stay opaque
            ca, cb, cc = _rgb(a), _rgb(b), _rgb(c) if c else None
            if ca is None or cb is None or cc is None:
                return a
            return a if sum((x - y) ** 2 for x, y in zip(ca, cc)) <= sum((x - y) ** 2 for x, y in zip(cb, cc)) else b
        pixels = [nearer(c) for c in pixels]
    if None in (a, b):
        fg, bg = (b if a is None else a), None
    else:
        fg = pixels[0]  # the first pixel is fg: half-blocks draw ▀ (top on bottom)
        bg = b if fg == a else a
    bits = sum(1 << i for i, c in enumerate(pixels) if c == fg)
    return bits, fg, bg, clashed
DEFAULT_SECONDS = 0.5


def parse_art(art: str) -> list[str]:
    """A text grid -> rows of equal width (blank lines around it are dropped)."""
    rows = art.strip("\n").split("\n")
    margin = min((len(r) - len(r.lstrip(" ")) for r in rows if r.strip()), default=0)  # allow indented art
    rows = [r[margin:] for r in rows]
    width = max((len(r) for r in rows), default=0)
    return [r.ljust(width, ".") for r in rows]


def scale_rows(rows: list[str], scale: int) -> list[str]:
    """Each pixel becomes a `scale`x`scale` block (nearest neighbour, so it stays crisp)."""
    if scale == 1:
        return rows
    return [("".join(ch * scale for ch in row)) for row in rows for _ in range(scale)]


def paint(art: str, top: int, left: int, patch: str) -> str:
    """`art` with `patch` drawn over it at (top, left); `.` in the patch keeps the
    pixel below, and what falls outside the art is cut off."""
    rows = [list(r) for r in parse_art(art)]
    for dy, line in enumerate(parse_art(patch)):
        for dx, ch in enumerate(line):
            y, x = top + dy, left + dx
            if ch not in TRANSPARENT and 0 <= y < len(rows) and 0 <= x < len(rows[y]):
                rows[y][x] = ch
    return "\n".join("".join(r) for r in rows)


class Sprite(Tw, Widget):
    """Pixel art from a text grid and a palette of colors (`#hex`, or `$token`
    to follow the theme). `scale` enlarges every pixel."""

    DEFAULT_CLS = "w-auto h-auto"

    def __init__(self, frames: Frame | Sequence[Frame], palette: Mapping[str, str], cls: str = "", *,
                 mode: str = "half", scale: int = 1, animate: bool = True, loop: bool = True,
                 id: str | None = None) -> None:
        super().__init__(id=id)
        if scale < 1:
            raise ValueError("scale must be at least 1")
        if mode not in MODES:
            raise ValueError(f"unknown sprite mode {mode!r}; use one of {', '.join(MODES)}")
        self.mode = mode
        self.palette = dict(palette)
        self.scale = scale
        self.animate = animate
        self.frame = 0
        self._timer: Timer | None = None
        self.set_frames(frames, loop=loop)
        self._tw_init(cls)

    # -- frames --------------------------------------------------------------
    def set_frames(self, frames: Frame | Sequence[Frame], *, loop: bool = True) -> None:
        """Replace the art (one frame, or a list of frames) and play it from the start."""
        if isinstance(frames, (str, tuple)):
            frames = [frames]
        parsed: list[tuple[list[str], float]] = []
        for f in frames:
            art, seconds = f if isinstance(f, tuple) else (f, DEFAULT_SECONDS)
            rows = parse_art(art)
            unknown = {ch for row in rows for ch in row} - set(self.palette) - TRANSPARENT
            if unknown:
                raise ValueError(f"sprite art uses colors missing from its palette: {''.join(sorted(unknown))}")
            parsed.append((rows, seconds))
        if not parsed:
            raise ValueError("a sprite needs at least one frame")
        self.frames = parsed
        self.loop = loop
        self.frame = 0
        self._rendered: dict[int, Content] = {}
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self.is_mounted:
            self._schedule()
        self.refresh(layout=True)

    @property
    def pixel_size(self) -> tuple[int, int]:
        """(width, height) of the art in pixels, after scaling."""
        rows = self.frames[0][0]
        return len(rows[0]) * self.scale if rows else 0, len(rows) * self.scale

    def on_mount(self) -> None:
        self._schedule()

    def _schedule(self) -> None:
        if self.animate and len(self.frames) > 1:
            self._timer = self.set_timer(self.frames[self.frame][1], self._advance)

    def _advance(self) -> None:
        self._timer = None
        if not self.loop and self.frame == len(self.frames) - 1:
            self.animation_finished()
            return
        if self.is_on_screen:  # no redraws on a hidden tab
            self.frame = (self.frame + 1) % len(self.frames)
            self.refresh()
        self._schedule()

    def animation_finished(self) -> None:
        """Called when a `loop=False` animation has shown its last frame."""

    # -- drawing -------------------------------------------------------------
    @property
    def cell_size(self) -> tuple[int, int]:
        """(columns, rows) the sprite takes."""
        across, down, _ = MODES[self.mode]
        width, height = self.pixel_size
        return -(-width // across), -(-height // down)

    def get_content_width(self, container: Size, viewport: Size) -> int:
        return self.cell_size[0]

    def get_content_height(self, container: Size, viewport: Size, width: int) -> int:
        return self.cell_size[1]

    def _cells(self, rows: list[str]) -> list[list[tuple[int, Color, Color, bool]]]:
        """The art cut into cells, each fitted to two colors."""
        rows = scale_rows(rows, self.scale)
        across, down, _ = MODES[self.mode]
        cols, lines = self.cell_size

        def color(x: int, y: int) -> Color:
            if y >= len(rows) or x >= len(rows[y]) or rows[y][x] in TRANSPARENT:
                return None
            return self.palette[rows[y][x]].lower()

        return [[fit_cell([color(cx * across + dx, cy * down + dy) for dy in range(down) for dx in range(across)])
                 for cx in range(cols)] for cy in range(lines)]

    def clashes(self, frame: int = 0) -> list[tuple[int, int]]:
        """(column, row) of every cell of a frame that needs more than two
        colors in this mode, and so is drawn approximately."""
        return [(x, y) for y, line in enumerate(self._cells(self.frames[frame][0]))
                for x, (*_, clashed) in enumerate(line) if clashed]

    def _draw(self, rows: list[str]) -> Content:
        glyphs = MODES[self.mode][2]
        lines = []
        for line in self._cells(rows):
            parts: list[Content] = []
            run, run_style = "", ""
            for bits, fg, bg, _ in line:
                style = "" if fg is None else (f"{fg} on {bg}" if bg else fg)
                if style != run_style and run:  # one span per run of equal styles
                    parts.append(Content.styled(run, run_style) if run_style else Content(run))
                    run = ""
                run += glyphs[bits]
                run_style = style
            if run:
                parts.append(Content.styled(run, run_style) if run_style else Content(run))
            lines.append(Content("").join(parts))
        return Content("\n").join(lines)

    def render(self) -> RenderResult:
        if self.frame not in self._rendered:
            self._rendered[self.frame] = self._draw(self.frames[self.frame][0])
        return self._rendered[self.frame]
