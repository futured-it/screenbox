"""The pixel buffer.

This module knows nothing about windows or SDL: it is the part of screenbox that
a student's code actually talks to, and it is fully testable without a display.

Pixels are stored as 4 bytes each (ARGB8888), so the buffer can be handed to the
GPU without any conversion. A screen is one of three modes:

``mono``  values 0 or 1 (anything truthy is white) — the original one-bit screen
``gray``  values 0–255
``rgb``   ``(r, g, b)`` or a packed ``0xRRGGBB``

Converting a value to bytes is therefore the only mode-specific step; everything
above this file (scaling, panning, inspecting, Retina) is colour-agnostic.
"""

from __future__ import annotations

from . import _png

BLACK = b"\x00\x00\x00\xff"
WHITE = b"\xff\xff\xff\xff"
MODES = ("mono", "gray", "rgb")

# Every grey as ready-to-write ARGB8888 bytes: one lookup instead of four bytes()
# calls per pixel, which matters when a student lights 16k pixels a frame.
_GREY = tuple(bytes((v, v, v, 255)) for v in range(256))

# Densities used by to_ascii() for the modes that have more than two values.
_RAMP = " .:-=+*#%@"


def _byte(value) -> int:
    """A 0–255 channel value. Out of range is clamped, like out-of-bounds pixels."""
    try:
        v = int(round(float(value)))
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{value!r} is not a colour value") from exc
    return 0 if v < 0 else 255 if v > 255 else v


def _pack_rgb(value) -> bytes:
    if isinstance(value, int) and not isinstance(value, bool):
        if value < 0 or value > 0xFFFFFF:
            value = max(0, min(0xFFFFFF, value))
        return bytes(((value & 255), (value >> 8) & 255, (value >> 16) & 255, 255))
    try:
        r, g, b = value
    except (TypeError, ValueError) as exc:
        raise TypeError(
            f"{value!r} is not a colour; use (r, g, b) or 0xRRGGBB"
        ) from exc
    return bytes((_byte(b), _byte(g), _byte(r), 255))


class Canvas:
    """A width x height grid of pixels.

    Coordinates are (x, y) with the origin in the top-left corner and y growing
    downwards. Writes outside the grid are clipped, not raised: a drawing lesson
    should not die on its first stray pixel. Reads outside the grid raise, because
    there is no sensible value to return and a silent read hides bugs in a
    student's index arithmetic.
    """

    __slots__ = ("width", "height", "clipped", "buf", "mode")

    def __init__(self, width: int, height: int, mode: str = "mono") -> None:
        if not isinstance(width, int) or not isinstance(height, int):
            raise TypeError("width and height must be integers")
        if width <= 0 or height <= 0:
            raise ValueError(f"width and height must be positive, got {width}x{height}")
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
        self.width = width
        self.height = height
        self.mode = mode
        self.buf = bytearray(width * height * 4)
        self.clipped = 0

    # -- writing ---------------------------------------------------------

    def _encode(self, value) -> bytes:
        if self.mode == "gray":
            return _GREY[_byte(value)]
        return _pack_rgb(value)

    def setpixel(self, x, y, value=1) -> None:
        """Set one pixel. The value means whatever this screen's mode says it does."""
        xi, yi = int(x), int(y)
        if not (0 <= xi < self.width and 0 <= yi < self.height):
            self.clipped += 1
            return
        offset = (yi * self.width + xi) * 4
        if self.mode == "mono":
            self.buf[offset : offset + 4] = WHITE if value else BLACK
        else:
            self.buf[offset : offset + 4] = self._encode(value)

    def clear(self, value=0) -> None:
        """Fill the whole screen with one value. Does not refresh the window."""
        if self.mode == "mono":
            self.buf[:] = (WHITE if value else BLACK) * (self.width * self.height)
        else:
            self.buf[:] = self._encode(value) * (self.width * self.height)

    def setframe(self, rows) -> None:
        """Replace the whole screen at once.

        Accepts a sequence of rows (``rows[y][x]``) or a flat sequence in
        row-major order. A flat ``bytes``/``bytearray`` is the fast path, and its
        layout depends on the mode: one byte per pixel for mono and gray, three
        (r, g, b) per pixel for rgb.
        """
        width, height = self.width, self.height
        if isinstance(rows, (bytes, bytearray, memoryview)):
            self._setframe_flat(rows)
            return

        if isinstance(rows, str):
            raise TypeError("setframe() takes rows of pixels, not a string")

        frame_rows = list(rows)
        if len(frame_rows) != height:
            raise ValueError(f"frame has {len(frame_rows)} rows, expected {height}")
        buf = self.buf
        encode = self._encode
        mono = self.mode == "mono"
        for y, row in enumerate(frame_rows):
            row = list(row)
            if len(row) != width:
                raise ValueError(f"row {y} has {len(row)} pixels, expected {width}")
            base = y * width * 4
            for x, value in enumerate(row):
                offset = base + x * 4
                if mono:
                    buf[offset : offset + 4] = WHITE if value else BLACK
                else:
                    buf[offset : offset + 4] = encode(value)

    def _setframe_flat(self, flat) -> None:
        width, height = self.width, self.height
        buf = self.buf
        if self.mode == "rgb":
            if len(flat) != width * height * 3:
                raise ValueError(
                    f"rgb frame has {len(flat)} bytes, expected {width * height * 3} "
                    f"({width}x{height}x3)"
                )
            count = width * height
            # Four strided copies instead of a per-pixel loop: this is the path
            # a whole photo takes, and 12 megapixels is 12 million iterations.
            buf[0::4] = flat[2::3]
            buf[1::4] = flat[1::3]
            buf[2::4] = flat[0::3]
            buf[3::4] = b"\xff" * count
            return

        if len(flat) != width * height:
            raise ValueError(
                f"flat frame has {len(flat)} values, expected {width * height}"
            )
        if self.mode == "gray":
            grey = _GREY
            for i, value in enumerate(flat):
                buf[i * 4 : i * 4 + 4] = grey[_byte(value)]
        else:
            for i, value in enumerate(flat):
                buf[i * 4 : i * 4 + 4] = WHITE if value else BLACK

    # -- reading ---------------------------------------------------------

    def getpixel(self, x, y):
        """Read one pixel back. Raises IndexError outside the screen."""
        xi, yi = int(x), int(y)
        if not (0 <= xi < self.width and 0 <= yi < self.height):
            raise IndexError(
                f"({xi}, {yi}) is outside the {self.width}x{self.height} screen"
            )
        offset = (yi * self.width + xi) * 4
        if self.mode == "mono":
            return 1 if self.buf[offset] else 0
        if self.mode == "gray":
            return self.buf[offset]
        return (self.buf[offset + 2], self.buf[offset + 1], self.buf[offset])

    def frame(self):
        """The whole screen as rows of values (0/1, 0–255, or (r, g, b))."""
        buf = self.buf
        width = self.width
        if self.mode == "mono":
            return [
                [1 if buf[(y * width + x) * 4] else 0 for x in range(width)]
                for y in range(self.height)
            ]
        if self.mode == "gray":
            return [
                [buf[(y * width + x) * 4] for x in range(width)]
                for y in range(self.height)
            ]
        return [
            [
                (buf[(y * width + x) * 4 + 2], buf[(y * width + x) * 4 + 1],
                 buf[(y * width + x) * 4])
                for x in range(width)
            ]
            for y in range(self.height)
        ]

    def to_rgb(self) -> bytes:
        """The screen as three bytes per pixel, row-major — what a PNG holds."""
        buf = self.buf
        count = self.width * self.height
        out = bytearray(count * 3)
        if self.mode == "rgb":
            for i in range(count):
                j = i * 4
                out[i * 3] = buf[j + 2]
                out[i * 3 + 1] = buf[j + 1]
                out[i * 3 + 2] = buf[j]
        else:
            for i in range(count):
                value = buf[i * 4]          # mono and gray are equal channels
                out[i * 3] = value
                out[i * 3 + 1] = value
                out[i * 3 + 2] = value
        return bytes(out)

    def save(self, path, scale: int = 1):
        """Write the screen to a PNG file and return the path written.

        ``scale`` blows the image up by a whole number with hard edges, for when
        you want the picture to look like the window rather than like the canvas
        (a 64x64 PNG is correct, but small).
        """
        if not isinstance(scale, int) or scale < 1:
            raise ValueError(f"scale must be a whole number >= 1, got {scale!r}")
        rgb = self.to_rgb()
        width, height = self.width, self.height
        if scale > 1:
            rgb = _png.upscale_rgb(rgb, width, height, scale)
        return _png.write_png(path, width * scale, height * scale, rgb)

    def to_ascii(self, on: str = "#", off: str = ".") -> str:
        """The screen as text.

        Mono keeps the original two-character form. Gray and rgb use a density
        ramp, which is enough to see a gradient or a Mandelbrot in a terminal.
        """
        buf = self.buf
        width = self.width
        if self.mode == "mono":
            if len(on) != 1 or len(off) != 1:
                raise ValueError("on and off must be single characters")
            return "\n".join(
                "".join(
                    on if buf[(y * width + x) * 4] else off for x in range(width)
                )
                for y in range(self.height)
            )
        ramp = _RAMP
        lines = []
        for y in range(self.height):
            chars = []
            base = y * width * 4
            for x in range(width):
                i = base + x * 4
                if self.mode == "gray":
                    level = buf[i]
                else:
                    level = int(0.2126 * buf[i + 2] + 0.7152 * buf[i + 1] + 0.0722 * buf[i])
                chars.append(ramp[min(9, level * 10 // 256)])
            lines.append("".join(chars))
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"<Canvas {self.width}x{self.height} {self.mode} clipped={self.clipped}>"
