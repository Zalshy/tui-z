"""Small helpers for reading what widgets render (import: `from helpers import plain`)."""

from __future__ import annotations

from tui_z.components.sprite import MODES


def plain_line(widget, y: int) -> str:
    """Text of one rendered line of a Line API widget (Table, LogView...)."""
    return "".join(seg.text for seg in widget.render_line(y))


def plain(widget) -> str:
    """Text a widget renders, without styles."""
    rendered = widget.render()
    return getattr(rendered, "plain", None) or str(rendered)


def pixels(content, palette: dict[str, str], mode: str = "half") -> list[str]:
    """Decode rendered cells back into pixel rows (keys of `palette`, `.` = transparent)."""
    across, down, glyphs = MODES[mode]
    bits_of = {g: b for b, g in glyphs.items()}
    key = {v.lower(): k for k, v in palette.items()}
    rows: list[str] = []
    for line in content.split("\n"):
        styles = [""] * len(line.plain)
        for span in line.spans:
            for i in range(span.start, span.end):
                styles[i] = str(span.style)
        block = [[] for _ in range(down)]
        for ch, style in zip(line.plain, styles):
            fg, _, bg = style.partition(" on ")
            bits = bits_of[ch]
            for i in range(across * down):
                on = bits >> i & 1
                color = (fg if on else bg) if style else ""
                block[i // across].append(key[color] if color else ".")
        rows += ["".join(r) for r in block]
    return rows
