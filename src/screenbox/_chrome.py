"""Window chrome: the status bar, the pixel grid used by the inspector, and the
hover crosshair. Everything here draws in *physical pixels*."""

from __future__ import annotations

import ctypes

import sdl2

from . import _theme as T


def _fill(ren, x: int, y: int, w: int, h: int) -> None:
    if w <= 0 or h <= 0:
        return
    rect = sdl2.SDL_Rect(int(x), int(y), int(w), int(h))
    sdl2.SDL_RenderFillRect(ren, ctypes.byref(rect))


def _clip(ren, x: int, y: int, w: int, h: int) -> None:
    rect = sdl2.SDL_Rect(int(x), int(y), int(w), int(h))
    sdl2.SDL_RenderSetClipRect(ren, ctypes.byref(rect))


def _unclip(ren) -> None:
    sdl2.SDL_RenderSetClipRect(ren, None)


def _swatch(ren, x: int, y: int, size: int, colour: tuple[int, int, int]) -> None:
    """A colour chip: filled with the pixel colour, outlined so black reads on a dark bar."""
    sdl2.SDL_SetRenderDrawColor(ren, *T.VALUE, 255)
    _fill(ren, x, y, size, size)
    sdl2.SDL_SetRenderDrawColor(ren, *colour, 255)
    inset = max(1, size // 8)
    _fill(ren, x + inset, y + inset, size - 2 * inset, size - 2 * inset)


def draw_status_bar(
    ren,
    text,
    ow: int,
    oh: int,
    dpi: float,
    hover: tuple[int, int] | None,
    colour_text: str,
    colour_rgb: tuple[int, int, int] | None,
    canvas_w: int,
    canvas_h: int,
    zoom_label: str,
    bar_px: int,
    show_link: bool = False,
    link_hover: bool = False,
) -> tuple[int, int, int, int] | None:
    """Draw the bar. Returns the clickable rect of the reset link, if drawn."""
    bar_y = oh - bar_px
    sdl2.SDL_SetRenderDrawColor(ren, *T.CHROME_BG, 255)
    _fill(ren, 0, bar_y, ow, bar_px)
    sdl2.SDL_SetRenderDrawColor(ren, *T.HAIRLINE, 255)
    _fill(ren, 0, bar_y, ow, 1)

    size = max(8, round(T.FONT_SIZE * dpi))
    pad = round(T.PADDING * dpi)
    gap = round(T.FIELD_GAP * dpi)
    group = round(T.GROUP_GAP * dpi)
    line_h = text.line_height(size)
    y = bar_y + (bar_px - line_h) // 2

    digits = max(2, len(str(max(canvas_w, canvas_h) - 1)))
    if hover is None:
        coords = f"{'–':>{digits}}, {'–':>{digits}}"
        colour = "–"
    else:
        coords = f"{hover[0]:>{digits}}, {hover[1]:>{digits}}"
        colour = colour_text

    # -- what fits -------------------------------------------------------
    # Priority: the pixel readout, then the colour, then the reset link, then
    # the zoom factor. Narrow windows shed from the right.
    left_w = text.width("x, y: ", size, T.LABEL) + text.width(coords, size, T.VALUE)
    side = max(6, round(T.SWATCH_SIZE * dpi)) if hover is not None else 0
    chip_w = side + gap if side else 0
    colour_w = (
        group
        + text.width("color:", size, T.LABEL)
        + gap
        + chip_w
        + text.width(colour, size, T.VALUE)
    )
    zoom_w = text.width(zoom_label, size, T.LABEL)
    link_w = text.width(T.LINK_TEXT, size, T.ACCENT) if show_link else 0
    short_w = text.width(T.LINK_SHORT, size, T.ACCENT) if show_link else 0

    link_text: str | None = None
    if show_link:
        options = [
            (True, T.LINK_TEXT, link_w, True),
            (True, T.LINK_TEXT, link_w, False),
            (True, T.LINK_SHORT, short_w, False),
            (False, T.LINK_SHORT, short_w, False),
            (False, None, 0, False),
        ]
    else:
        options = [(True, None, 0, True), (True, None, 0, False)]

    avail = ow - pad
    use_colour, link_text, link_w, use_zoom = options[-1]
    for option in options:
        w = left_w + (colour_w if option[0] else 0)
        if option[1]:
            w += group + option[2]
        if option[3]:
            w += group + zoom_w
        if w <= avail:
            use_colour, link_text, link_w, use_zoom = option
            break

    # -- draw ------------------------------------------------------------
    x = pad
    x += text.draw("x, y: ", x, y, size, T.LABEL)
    x += text.draw(coords, x, y, size, T.VALUE)

    if use_colour:
        _colour_group(
            ren, text, x, y, size, line_h, colour, colour_rgb, side, gap, group, True
        )

    link_rect = None
    if link_text:
        lx = avail - (zoom_w + group if use_zoom else 0) - link_w
        weight = max(1, round(dpi * 0.75))
        text.draw(link_text, lx, y, size, T.ACCENT_HOT if link_hover else T.ACCENT)
        if link_hover:
            # A colour shift alone is too subtle at 13px; underline like a link.
            baseline = y + text.height(link_text, size, T.ACCENT_HOT)
            sdl2.SDL_SetRenderDrawColor(ren, *T.ACCENT_HOT, 255)
            _fill(ren, lx, baseline + 1, link_w, weight)
        link_rect = (lx, y, link_w, line_h)
    if use_zoom:
        text.draw(zoom_label, avail, y, size, T.LABEL, align="right")
    return link_rect


def _colour_group(
    ren, text, x, y, size, line_h, colour, colour_rgb, side, gap, group, with_label
) -> None:
    x += group
    if with_label:
        x += text.draw("color:", x, y, size, T.LABEL)
        x += gap
    if side and colour_rgb is not None:
        _swatch(ren, x, y + (line_h - side) // 2, side, colour_rgb)
        x += side + gap
    text.draw(colour, x, y, size, T.VALUE)


class StripeBackdrop:
    """The hatched field behind the canvas.

    Built as one repeating tile and blitted a few times per frame, because a
    45-degree hatch drawn as geometry would be thousands of primitives. The tile
    is generated on first use (only when the canvas is actually smaller than the
    window) and rebuilt if the display scale changes.
    """

    def __init__(self, renderer) -> None:
        self.ren = renderer
        self._tex = None
        self._dpi = 0.0
        self._tile = 0

    def _build(self, dpi: float) -> None:
        band = max(2, round(T.STRIPE_WIDTH * dpi))
        period = 2 * band
        repeats = max(1, round(160 / period))
        size = period * repeats          # a whole number of periods, so it tiles

        def pixel(c) -> bytes:
            return bytes((c[2], c[1], c[0], 255))

        a, b = pixel(T.STRIPE_A), pixel(T.STRIPE_B)
        row = bytearray()
        for x in range(size):
            row += a if (x // band) % 2 == 0 else b
        row = bytes(row)

        buf = bytearray(size * size * 4)
        stride = size * 4
        for y in range(size):
            shift = (y % period) * 4          # a diagonal is just a shifted row
            buf[y * stride : (y + 1) * stride] = row[shift:] + row[:shift]

        if self._tex:
            sdl2.SDL_DestroyTexture(self._tex)
        self._tex = sdl2.SDL_CreateTexture(
            self.ren,
            sdl2.SDL_PIXELFORMAT_ARGB8888,
            sdl2.SDL_TEXTUREACCESS_STATIC,
            size,
            size,
        )
        pixels = (ctypes.c_ubyte * len(buf)).from_buffer(buf)
        sdl2.SDL_UpdateTexture(self._tex, None, pixels, stride)
        sdl2.SDL_SetTextureBlendMode(self._tex, sdl2.SDL_BLENDMODE_BLEND)
        self._tile = size
        self._dpi = dpi

    def draw(self, ow: int, area_h: int, dpi: float, strength: float) -> None:
        if strength <= 0.01:
            return
        if self._tex is None or abs(dpi - self._dpi) > 1e-9:
            self._build(dpi)
        sdl2.SDL_SetTextureAlphaMod(self._tex, int(255 * min(1.0, strength)))
        tile = self._tile
        for ty in range(0, area_h, tile):
            for tx in range(0, ow, tile):
                dst = sdl2.SDL_Rect(tx, ty, tile, tile)
                sdl2.SDL_RenderCopy(self.ren, self._tex, None, ctypes.byref(dst))

    def close(self) -> None:
        if self._tex:
            sdl2.SDL_DestroyTexture(self._tex)
            self._tex = None


def draw_grid(
    ren,
    rx: int,
    ry: int,
    cw: int,
    ch: int,
    scale: float,
    strength: float,
    dpi: float,
    canvas_w: int,
    canvas_h: int,
) -> None:
    """Inspector grid: a grey band straddling every pixel boundary, which makes each
    lit pixel look inset without ever touching the pixel data.

    Lines are placed from the fractional scale, so the grid tracks the image
    exactly even while a zoom animation is in flight.
    """
    if strength <= 0.01:
        return
    # The gap is specified in points so the look is identical on Retina and
    # non-Retina, and it grows with the pixel size so it never eats a small texel.
    texel_pt = scale / dpi          # = zoom: points per canvas pixel
    gap = max(1, round(min(2.0, max(1.0, texel_pt * 0.18)) * strength * dpi))
    half = gap // 2
    sdl2.SDL_SetRenderDrawColor(ren, *T.GRID, int(255 * strength * 0.8))
    for k in range(1, canvas_w):
        _fill(ren, rx + round(k * scale) - half, ry, gap, ch)
    for k in range(1, canvas_h):
        _fill(ren, rx, ry + round(k * scale) - half, cw, gap)


def draw_crosshair(ren, rx: int, ry: int, scale: float, hx: int, hy: int, dpi: float) -> None:
    size = max(1, round(scale))
    thickness = max(1, round(dpi))
    if size < thickness * 2 + 2:
        thickness = 1
    x = rx + round(hx * scale)
    y = ry + round(hy * scale)
    sdl2.SDL_SetRenderDrawColor(ren, *T.ACCENT, 255)
    _fill(ren, x, y, size, thickness)
    _fill(ren, x, y + size - thickness, size, thickness)
    _fill(ren, x, y, thickness, size)
    _fill(ren, x + size - thickness, y, thickness, size)
