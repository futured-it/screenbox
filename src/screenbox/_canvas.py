"""The pixel buffer.

This module knows nothing about windows or SDL: it is the part of screenbox that
a student's code actually talks to, and it is fully testable without a display.

Pixels are stored as 4 bytes each (ARGB8888) so the buffer can be handed to the
GPU without any conversion. For monochrome that is wasteful in bytes but costs
nothing in time, and it means a colour screen later is a different set of
constants rather than a different data model.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

# ARGB8888, alpha last in memory (little-endian). Black and white are symmetric
# across byte order, so these are correct on every platform we support.
BLACK = b"\x00\x00\x00\xff"
WHITE = b"\xff\xff\xff\xff"


class Canvas:
    """A width x height grid of monochrome pixels.

    Coordinates are (x, y) with the origin in the top-left corner and y growing
    downwards. Writes outside the grid are clipped, not raised: a drawing lesson
    should not die on its first stray pixel. Reads outside the grid raise, because
    there is no sensible value to return and a silent read hides bugs in a
    student's index arithmetic.
    """

    __slots__ = ("width", "height", "clipped", "buf")

    def __init__(self, width: int, height: int) -> None:
        if not isinstance(width, int) or not isinstance(height, int):
            raise TypeError("width and height must be integers")
        if width <= 0 or height <= 0:
            raise ValueError(f"width and height must be positive, got {width}x{height}")
        self.width = width
        self.height = height
        self.buf = bytearray(width * height * 4)
        self.clipped = 0

    # -- writing ---------------------------------------------------------

    def setpixel(self, x, y, value=1) -> None:
        """Light a pixel. ``value`` is 0/black or 1/white; anything truthy is white."""
        xi, yi = int(x), int(y)
        if 0 <= xi < self.width and 0 <= yi < self.height:
            offset = (yi * self.width + xi) * 4
            self.buf[offset : offset + 4] = WHITE if value else BLACK
        else:
            self.clipped += 1

    def clear(self, value=0) -> None:
        """Fill the whole screen with one colour. Does not refresh the window."""
        self.buf[:] = (WHITE if value else BLACK) * (self.width * self.height)

    def setframe(self, rows) -> None:
        """Replace the whole screen at once.

        Accepts a sequence of rows (rows[y][x], each 0/1) or a flat sequence of
        width*height values in row-major order.
        """
        width, height = self.width, self.height
        if isinstance(rows, (bytes, bytearray, memoryview)):
            flat = rows
            if len(flat) != width * height:
                raise ValueError(
                    f"flat frame has {len(flat)} values, expected {width * height}"
                )
            buf = self.buf
            for i, value in enumerate(flat):
                offset = i * 4
                buf[offset : offset + 4] = WHITE if value else BLACK
            return

        if isinstance(rows, str):
            raise TypeError("setframe() takes rows of pixels, not a string")

        frame_rows = list(rows)
        if len(frame_rows) != height:
            raise ValueError(
                f"frame has {len(frame_rows)} rows, expected {height}"
            )
        buf = self.buf
        for y, row in enumerate(frame_rows):
            row = list(row)
            if len(row) != width:
                raise ValueError(
                    f"row {y} has {len(row)} pixels, expected {width}"
                )
            base = y * width * 4
            for x, value in enumerate(row):
                offset = base + x * 4
                buf[offset : offset + 4] = WHITE if value else BLACK

    # -- reading ---------------------------------------------------------

    def getpixel(self, x, y) -> int:
        """Return 0 or 1 for one pixel. Raises IndexError outside the screen."""
        xi, yi = int(x), int(y)
        if not (0 <= xi < self.width and 0 <= yi < self.height):
            raise IndexError(
                f"({xi}, {yi}) is outside the {self.width}x{self.height} screen"
            )
        return 1 if self.buf[(yi * self.width + xi) * 4] else 0

    def frame(self) -> list[list[int]]:
        """The whole screen as rows of 0/1 (handy for tests and comparisons)."""
        buf = self.buf
        width = self.width
        return [
            [1 if buf[(y * width + x) * 4] else 0 for x in range(width)]
            for y in range(self.height)
        ]

    def to_ascii(self, on: str = "#", off: str = ".") -> str:
        """The screen as text, one character per pixel."""
        if len(on) != 1 or len(off) != 1:
            raise ValueError("on and off must be single characters")
        buf = self.buf
        width = self.width
        lines = []
        for y in range(self.height):
            base = y * width * 4
            lines.append("".join(on if buf[base + x * 4] else off for x in range(width)))
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"<Canvas {self.width}x{self.height} clipped={self.clipped}>"
