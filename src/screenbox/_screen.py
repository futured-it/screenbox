"""The student-facing object.

``Screen`` is deliberately thin: four drawing methods, one of which puts the
pixels on screen. Everything about windows, scaling and inspection lives in the
viewer and is invisible from here.
"""

from __future__ import annotations

import atexit
import os

from ._canvas import Canvas

_VIEWERS = []


def _hold_open() -> None:
    """When the script ends, keep the window alive until it is closed."""
    for viewer in list(_VIEWERS):
        if not viewer.closed:
            viewer.hold()


atexit.register(_hold_open)


_MODE_LABEL = {"mono": "Monochrome", "gray": "Grayscale", "rgb": "RGB"}


def default_title(width: int, height: int, mode: str = "mono") -> str:
    return f"{_MODE_LABEL[mode]}, {width}×{height} pixel"


class Screen:
    """A virtual monochrome display of ``width`` x ``height`` pixels.

    Coordinates start at (0, 0) in the top-left corner; x grows right and y grows
    down. Drawing outside the screen is clipped, not an error.

    Pass ``view=False`` (or set ``SCREENBOX_HEADLESS=1``) for a screen with no
    window — useful for tests, for printing a frame as text, or on a machine
    without a display.
    """

    def __init__(
        self,
        width: int,
        height: int,
        *,
        mode: str = "mono",
        title: str | None = None,
        zoom: float = 8.0,
        view: bool = True,
    ) -> None:
        self._canvas = Canvas(width, height, mode)
        self._title = title or default_title(width, height, mode)
        self._viewer = None
        if view and not os.environ.get("SCREENBOX_HEADLESS"):
            from ._viewer import Viewer

            self._viewer = Viewer(self._canvas, self._title, zoom)
            _VIEWERS.append(self._viewer)

    # -- drawing ---------------------------------------------------------

    def setpixel(self, x, y, value=1) -> None:
        """Set one pixel: 0 is black, 1 is white."""
        self._canvas.setpixel(x, y, value)

    def clear(self, value=0) -> None:
        """Fill the screen with one colour (0 black, 1 white)."""
        self._canvas.clear(value)

    def setframe(self, columns) -> None:
        """Replace the whole screen: columns of values (``[x][y]``), or flat bytes."""
        self._canvas.setframe(columns)

    def refresh(self) -> None:
        """Show the screen. Blocks until the window has finished animating.

        This already waits for the display, so a ``while True:`` loop of draw +
        refresh runs at the screen's refresh rate without any ``sleep()``.
        """
        if self._viewer is not None:
            self._viewer.refresh()

    def wait(self, seconds: float) -> None:
        """Keep the current frame on screen for ``seconds``, without freezing it.

        Use this instead of ``time.sleep()``: sleeping in your own code stops the
        window pumping events, so zooming and the inspector go dead until it
        wakes up. The delay counts from when the frame was drawn, so
        ``refresh(); wait(1/60)`` does not wait twice.
        """
        if self._viewer is not None:
            self._viewer.wait(seconds)

    # -- reading ---------------------------------------------------------

    def getpixel(self, x, y) -> int:
        """Read one pixel back (0 or 1). Raises IndexError outside the screen."""
        return self._canvas.getpixel(x, y)

    def frame(self, *, list: bool = False):
        """The whole screen as pixels: bytes by default, ``list=True`` for columns.

        Bytes come back in the same layout ``setframe()`` takes; columns are
        ``columns[x][y]``, the same order as ``setpixel(x, y)``.
        """
        return self._canvas.frame(list=list)

    def to_ascii(self, on: str = "#", off: str = ".") -> str:
        """The whole screen as text, one character per pixel."""
        return self._canvas.to_ascii(on, off)

    # -- window ----------------------------------------------------------

    def save(self, path, scale: int = 1):
        """Write the screen to a PNG and return the path written.

        Saves the canvas itself, not the window: what a student hands in is the
        64x64 (or 96x96) image, exact to the pixel. ``scale=8`` blows it up with
        hard edges if you want it to look like the window.
        """
        return self._canvas.save(path, scale)

    def close(self) -> None:
        """Close the window now. Otherwise it stays open until you close it."""
        if self._viewer is not None:
            self._viewer.close()
            if self._viewer in _VIEWERS:
                _VIEWERS.remove(self._viewer)
            self._viewer = None

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        self._title = str(value)
        if self._viewer is not None:
            self._viewer.title = self._title

    @property
    def mode(self) -> str:
        """``"mono"``, ``"gray"`` or ``"rgb"``."""
        return self._canvas.mode

    @property
    def width(self) -> int:
        return self._canvas.width

    @property
    def height(self) -> int:
        return self._canvas.height

    @property
    def clipped(self) -> int:
        """How many pixels have been drawn outside the screen so far."""
        return self._canvas.clipped

    def __repr__(self) -> str:
        mode = "window" if self._viewer is not None else "headless"
        return f"<Screen {self.width}x{self.height} {mode}>"
