"""Dev tool: render states of the window and save them as PNGs.

We cannot screenshot the window on this machine (no Screen Recording permission),
so we read the frames back out of the renderer instead. That also means these
images are exactly what we drew, at native resolution, with no compositor in
between.

    uv run python dev/probe.py out/
"""

from __future__ import annotations

import ctypes
import math
import os
import struct
import sys
import zlib
from pathlib import Path

import sdl2

from screenbox._canvas import Canvas
from screenbox._viewer import Viewer


def read_frame(ren, ow: int, oh: int) -> bytes:
    buf = bytearray(ow * oh * 4)
    pixels = (ctypes.c_ubyte * len(buf)).from_buffer(buf)
    sdl2.SDL_RenderReadPixels(ren, None, sdl2.SDL_PIXELFORMAT_ARGB8888, pixels, ow * 4)
    return bytes(buf)


def write_png(path: Path, w: int, h: int, bgra: bytes) -> None:
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        start = y * w * 4
        for x in range(w):
            i = start + x * 4
            raw += bytes((bgra[i + 2], bgra[i + 1], bgra[i], 255))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


def line_pattern(c: Canvas) -> None:
    for x in range(c.width):
        c.setpixel(x, int(0.5 * x + 10), 1)
        c.setpixel(x, int(0.9 * x), 1)
        c.setpixel(x, int(0.1 * x + 40), 1)


def shot(viewer: Viewer, path: Path) -> None:
    viewer._render(present=False)
    ow, oh, _ = viewer._geom()
    frame = read_frame(viewer.ren, ow, oh)
    write_png(path, ow, oh, frame)
    print(f"{path.name}: {ow}x{oh}")


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "out")
    out.mkdir(parents=True, exist_ok=True)
    which = os.environ.get("PROBE", "all")

    if which in ("all", "mono"):
        canvas = Canvas(64, 64)
        line_pattern(canvas)
        viewer = Viewer(canvas, "Monochrome, 64×64 pixel")
        viewer.hover = (7, 13)
        shot(viewer, out / "01-default.png")

        viewer.insp = 1.0
        viewer.insp_target = 1.0
        shot(viewer, out / "02-inspector.png")

        # A genuine in-flight frame: fractional scale, inspector half-open.
        # A settled zoom is always a whole number of pixels, so this state can
        # only exist mid-animation.
        viewer.insp = 0.45
        viewer.insp_target = 1.0
        viewer.cam.zoom_at(300.0, 250.0, 1.7)
        for _ in range(3):
            viewer.cam.update(1 / 60)
            viewer.cam.clamp(*viewer._area_pts()[:2])
        viewer.hover = (7, 13)
        shot(viewer, out / "03-mid-zoom.png")

        viewer.insp = 0.0
        # A settled zoom is always a whole physical pixel, so reset through the
        # camera rather than assigning a fractional zoom.
        area_w, area_h, _ = viewer._area_pts()
        viewer.cam.reset(2.5, area_w, area_h)
        viewer.hover = None
        shot(viewer, out / "04-zoomed-out.png")

        # The reset affordance: only shown when the zoom is off the default.
        area_w, area_h, _ = viewer._area_pts()
        viewer.cam.reset(8.0, area_w, area_h)
        viewer.cam.zoom_at(300.0, 250.0, math.exp(0.12), snap_raw=True)
        viewer.cam.update(1.0)
        viewer.hover = None
        shot(viewer, out / "08-reset-link.png")
        viewer._link_hover = True
        viewer._dirty = True
        shot(viewer, out / "09-reset-link-hover.png")
        viewer.close()

    if which in ("all", "retina"):
        # Emulate Retina: a 32-pixel canvas at 8 points per pixel is 256 points
        # wide. A real Retina window of that size is 512 physical pixels, so we
        # make the window 512 points and tell the viewer the density is 2. The
        # viewer then lays out a 256-point window and draws it into 512 pixels —
        # exactly the geometry macOS gives us.
        canvas = Canvas(32, 32)
        for x in range(32):
            canvas.setpixel(x, int(0.5 * x + 4), 1)
            canvas.setpixel(x, int(0.9 * x), 1)
        old = os.environ.get("SCREENBOX_DPI")
        os.environ["SCREENBOX_DPI"] = "2"
        try:
            viewer = Viewer(canvas, "Monochrome, 32×32 pixel")
            sdl2.SDL_SetWindowSize(viewer.win, 512, 572)
            sdl2.SDL_PumpEvents()
            viewer.cam.centre(*viewer._area_pts()[:2])
            viewer.hover = (6, 9)
            shot(viewer, out / "05-retina-2x.png")
            viewer.insp = 1.0
            viewer.insp_target = 1.0
            shot(viewer, out / "06-retina-inspector.png")
            viewer.close()
        finally:
            if old is None:
                os.environ.pop("SCREENBOX_DPI", None)
            else:
                os.environ["SCREENBOX_DPI"] = old


if __name__ == "__main__":
    main()
