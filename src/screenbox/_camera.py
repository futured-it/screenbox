"""Camera: which part of the canvas is on screen, and how big a pixel is.

Everything here is in *points*, not physical pixels. The viewer converts once,
at draw time. That keeps the maths resolution-independent and means moving the
window to a Retina display does not change the geometry, only the sampling.

Zoom has two layers on purpose:

``target_raw``  the accumulated, unquantised zoom — every bit of wheel input
                lands here, so small trackpad deltas are never lost.
``target``      ``target_raw`` snapped to a whole physical pixel per canvas
                pixel. This is what the animation aims at, so a zoom always
                comes to rest on an exact pixel size instead of stopping
                between two of them (which would pop when it settled).

``zoom`` itself is continuous while it eases, and is drawn at its true fraction;
only the destination is rounded when the texture is blitted. Snapping the zoom
mid-animation is what makes a zoomed canvas jump around: at 8x, one whole pixel
of snapping moves the far edge of a 64-wide canvas by 64 pixels at once.
"""

from __future__ import annotations

import math

from . import _theme as T


class Camera:
    def __init__(self, width: int, height: int, zoom: float = T.DEFAULT_ZOOM) -> None:
        self.w = width
        self.h = height
        self.zoom = float(zoom)          # points per canvas pixel (continuous)
        self.target_raw = float(zoom)    # unquantised accumulation of input
        self.target = float(zoom)        # whole-physical-pixel goal
        self.quantum = 1.0               # points per physical pixel (1 / dpi)
        # Top-left corner of canvas pixel (0, 0), in points, inside the canvas area.
        self.ox = 0.0
        self.oy = 0.0
        # While zooming we hold one canvas position under one screen position.
        self._anchor: tuple[float, float, float, float] | None = None

    # -- state -----------------------------------------------------------

    @property
    def settled(self) -> bool:
        return abs(self.target - self.zoom) <= T.SETTLE_EPS and self._anchor is None

    @property
    def display_width(self) -> float:
        return self.w * self.zoom

    @property
    def display_height(self) -> float:
        return self.h * self.zoom

    # -- zoom quantisation -----------------------------------------------

    def set_quantum(self, quantum: float) -> None:
        """Tell the camera how many points one physical pixel is (1 / dpi)."""
        if quantum <= 0 or quantum == self.quantum:
            return
        self.quantum = quantum
        self.target = self._snap(self.target_raw)
        if self._anchor is None and abs(self.target - self.zoom) <= T.SETTLE_EPS:
            # Nothing in flight (e.g. dragged to another display): land on the
            # new grid rather than animating a sub-pixel correction.
            self.zoom = self.target

    def _snap(self, zoom: float) -> float:
        q = self.quantum
        snapped = round(zoom / q) * q
        return min(T.MAX_ZOOM, max(T.MIN_ZOOM, snapped))

    # -- commands --------------------------------------------------------

    def centre(self, area_w: float, area_h: float) -> None:
        self.ox = (area_w - self.display_width) / 2.0
        self.oy = (area_h - self.display_height) / 2.0
        self.clamp(area_w, area_h)

    def reset(self, zoom: float, area_w: float, area_h: float) -> None:
        self.target_raw = float(zoom)
        self.zoom = self.target = self._snap(self.target_raw)
        self._anchor = None
        self.centre(area_w, area_h)

    def fit(self, area_w: float, area_h: float, dpi: float) -> None:
        """Largest whole-pixel scale that shows the entire canvas."""
        avail_w = max(1.0, area_w - 2 * T.FIT_MARGIN)
        avail_h = max(1.0, area_h - 2 * T.FIT_MARGIN)
        texel_px = int(min(avail_w * dpi / self.w, avail_h * dpi / self.h))
        texel_px = max(1, texel_px)
        self.target_raw = texel_px / dpi
        self.zoom = self.target = self._snap(self.target_raw)
        self._anchor = None
        self.centre(area_w, area_h)

    def zoom_at(
        self, sx: float, sy: float, factor: float, snap_raw: bool = False
    ) -> None:
        """Zoom by ``factor`` while keeping the canvas point under (sx, sy) put.

        ``snap_raw`` re-anchors the accumulator to the pixel grid after the step,
        which is what a discrete wheel notch wants: each notch is a fixed ratio
        of an already-whole size, so steps stay even. Fine-grained trackpad
        input must not do this, or small movements would be rounded away.
        """
        tx = (sx - self.ox) / self.zoom
        ty = (sy - self.oy) / self.zoom
        self._anchor = (sx, sy, tx, ty)
        self.target_raw = min(
            T.MAX_ZOOM * 4.0, max(T.MIN_ZOOM / 4.0, self.target_raw * factor)
        )
        if snap_raw:
            self.target_raw = self._snap(self.target_raw)
        before = self.target
        self.target = self._snap(self.target_raw)
        if snap_raw and factor != 1.0 and self.target == before:
            # Rounding can trap a discrete notch in place: at 4x, one notch
            # out (0.887) lands on 3.55, which rounds straight back to 4. A
            # notch must always move at least one whole pixel.
            nudge = self.quantum if factor > 1.0 else -self.quantum
            self.target = min(T.MAX_ZOOM, max(T.MIN_ZOOM, before + nudge))
            self.target_raw = self.target
        if abs(self.target - self.zoom) <= T.SETTLE_EPS:
            self.zoom = self.target

    def pan(self, dx: float, dy: float, area_w: float, area_h: float) -> None:
        self.ox += dx
        self.oy += dy
        self.clamp(area_w, area_h)

    # -- per-frame -------------------------------------------------------

    def update(self, dt: float) -> None:
        if abs(self.target - self.zoom) > T.SETTLE_EPS:
            k = 1.0 - math.exp(-max(dt, 0.0) / T.ZOOM_TAU)
            self.zoom += (self.target - self.zoom) * k
            if abs(self.target - self.zoom) <= T.SETTLE_EPS / 4:
                self.zoom = self.target
        else:
            self.zoom = self.target

        # Re-apply the anchor after *every* change, including the final snap:
        # nudging the zoom without correcting the origin is what makes a
        # zoom-to-cursor drift by a pixel or two.
        if self._anchor is not None:
            sx, sy, tx, ty = self._anchor
            self.ox = sx - tx * self.zoom
            self.oy = sy - ty * self.zoom
            if self.zoom == self.target:
                self._anchor = None

    def clamp(self, area_w: float, area_h: float) -> None:
        """Keep the canvas on screen: centred when small, flush when large."""
        disp_w = self.display_width
        disp_h = self.display_height
        if disp_w <= area_w:
            self.ox = (area_w - disp_w) / 2.0
        else:
            self.ox = min(0.0, max(area_w - disp_w, self.ox))
        if disp_h <= area_h:
            self.oy = (area_h - disp_h) / 2.0
        else:
            self.oy = min(0.0, max(area_h - disp_h, self.oy))

    def canvas_point(self, sx: float, sy: float) -> tuple[float, float]:
        """Screen point (in canvas-area space) -> fractional canvas coordinates."""
        return (sx - self.ox) / self.zoom, (sy - self.oy) / self.zoom

    def screen_point(self, cx: float, cy: float) -> tuple[float, float]:
        return self.ox + cx * self.zoom, self.oy + cy * self.zoom
