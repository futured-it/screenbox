"""Turning the camera state into a rectangle of physical pixels.

This is the only place where a point becomes a pixel, which is why it is a plain
function with no SDL in it: it is the part of the Retina story that is easy to
get subtly wrong, so it is the part that is tested.

The scale stays fractional on purpose. It is only a whole number when a zoom has
settled (the target is quantised to physical pixels), so a size change of one
pixel at a time is all a settled image ever needs.
"""

from __future__ import annotations

from typing import NamedTuple

from . import _theme as T


class Layout(NamedTuple):
    bar: int        # status bar height, physical pixels
    area_h: int     # height available to the canvas
    scale: float    # physical pixels per canvas pixel (whole when settled)
    x: int          # canvas rect, physical pixels
    y: int
    w: int
    h: int
    cols: int       # canvas size, for hit testing
    rows: int


def compute(
    canvas_w: int,
    canvas_h: int,
    zoom: float,
    ox: float,
    oy: float,
    out_w: int,
    out_h: int,
    dpi: float,
    bar_pt: float = T.STATUS_BAR_HEIGHT,
) -> Layout:
    bar = round(bar_pt * dpi)
    area_h = max(1, out_h - bar)
    scale = max(0.02, zoom * dpi)

    w = max(1, round(canvas_w * scale))
    h = max(1, round(canvas_h * scale))

    # Centre when the canvas fits, otherwise clamp so it can never be lost.
    if w <= out_w:
        x = (out_w - w) // 2
    else:
        x = min(0, max(out_w - w, round(ox * dpi)))
    if h <= area_h:
        y = (area_h - h) // 2
    else:
        y = min(0, max(area_h - h, round(oy * dpi)))

    return Layout(bar, area_h, scale, x, y, w, h, canvas_w, canvas_h)


def hit_test(layout: Layout, px: float, py: float) -> tuple[int, int] | None:
    """Cursor position in physical pixels -> canvas pixel, or None."""
    if not (layout.x <= px < layout.x + layout.w):
        return None
    if not (layout.y <= py < layout.y + layout.h) or py >= layout.area_h:
        return None
    cx = min(layout.cols - 1, int((px - layout.x) / layout.scale))
    cy = min(layout.rows - 1, int((py - layout.y) / layout.scale))
    return cx, cy
