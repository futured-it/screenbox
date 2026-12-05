"""The window: SDL lifecycle, input, and the frame loop.

Design notes worth keeping in mind while reading this:

* All geometry is computed in points and converted to physical pixels exactly
  once per frame. On a Retina display that factor is 2, and every texel edge
  still lands on a whole physical pixel.
* ``refresh()`` presents one frame and then keeps going until every animation it
  owns has settled, so a student never sees a half-zoomed frame.
* Nothing here runs on another thread: macOS requires window and event work on
  the main thread, so the student's Python and our loop take turns.
"""

from __future__ import annotations

import ctypes
import math
import os
import time
from ctypes import byref, c_int

import sdl2
from sdl2 import sdlttf as ttf

from . import _theme as T
from . import _layout as layout
from . import _scroll
from ._camera import Camera
from ._chrome import StripeBackdrop, draw_crosshair, draw_grid, draw_status_bar
from ._text import TextRenderer

_OPEN_VIEWERS = 0


def _ease(p: float) -> float:
    p = min(1.0, max(0.0, p))
    return p * p * (3.0 - 2.0 * p)


def _text(name: str) -> bytes:
    return str(name).encode("utf-8")


class Viewer:
    def __init__(self, canvas, title: str, zoom: float = T.DEFAULT_ZOOM) -> None:
        global _OPEN_VIEWERS

        self.canvas = canvas
        self._title = title
        self._closed = False
        self._destroyed = False
        self._dirty = True
        self._last = time.perf_counter()
        self._dpi = 0.0
        self._ow = 0
        self._oh = 0
        self._win_pt = (canvas.width * zoom, canvas.height * zoom)
        self.hover: tuple[int, int] | None = None
        self._panning = False
        self._pan_anchor: tuple[int, int] | None = None
        self.insp = 0.0
        self.insp_target = 0.0
        self._event = sdl2.SDL_Event()
        self._fps = 60.0
        self._presented_at = time.perf_counter()
        self._returned_at = time.perf_counter()
        self._sleep_bias = 0.0
        self._wait_end = 0.0
        # Scroll input is summed per frame, not applied per event: see _scroll.
        self._wheel = 0.0
        self._wheel_at = (0.0, 0.0)
        self._wheel_lock_until = 0.0
        self._pinch = 0.0
        self._pinch_at = (0.0, 0.0)
        self.text: TextRenderer | None = None
        self.win = None
        self.ren = None
        self.tex = None
        self._cursor_pan = None
        self._cursor_hand = None
        self._cursor_kind = "arrow"
        self._pixels = None
        self.backdrop = None
        self._link_rect: tuple[int, int, int, int] | None = None
        self._link_hover = False
        self._last_view: tuple | None = None

        if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO | sdl2.SDL_INIT_EVENTS) != 0:
            raise RuntimeError(
                "SDL could not start: "
                + sdl2.SDL_GetError().decode(errors="replace")
            )
        self._sdl_up = True
        if ttf.TTF_Init() != 0:
            self.close()
            raise RuntimeError(
                "SDL_ttf could not start: "
                + ttf.TTF_GetError().decode(errors="replace")
            )

        try:
            zoom, w_pt, h_pt = self._initial_size(canvas, zoom)
            self._win_pt = (w_pt, h_pt)
            # What "Return to default" and R go back to: the zoom this window
            # opened at (which is the requested one unless it had to be scaled
            # down to fit the display).
            self._default_zoom = float(zoom)

            sdl2.SDL_SetHint(sdl2.SDL_HINT_RENDER_SCALE_QUALITY, b"0")
            self.win = sdl2.SDL_CreateWindow(
                _text(title),
                sdl2.SDL_WINDOWPOS_CENTERED,
                sdl2.SDL_WINDOWPOS_CENTERED,
                w_pt,
                h_pt,
                sdl2.SDL_WINDOW_SHOWN
                | sdl2.SDL_WINDOW_RESIZABLE
                | sdl2.SDL_WINDOW_ALLOW_HIGHDPI,
            )
            if not self.win:
                raise RuntimeError("could not create a window: " + self._err())
            sdl2.SDL_SetWindowMinimumSize(self.win, 320, 180)

            self.ren = sdl2.SDL_CreateRenderer(
                self.win, -1, sdl2.SDL_RENDERER_ACCELERATED | sdl2.SDL_RENDERER_PRESENTVSYNC
            )
            if not self.ren:
                raise RuntimeError("could not create a renderer: " + self._err())
            # Never let SDL scale for us: we draw in physical pixels, ourselves.
            sdl2.SDL_RenderSetLogicalSize(self.ren, 0, 0)
            sdl2.SDL_SetRenderDrawBlendMode(self.ren, sdl2.SDL_BLENDMODE_BLEND)

            self.tex = sdl2.SDL_CreateTexture(
                self.ren,
                sdl2.SDL_PIXELFORMAT_ARGB8888,
                sdl2.SDL_TEXTUREACCESS_STREAMING,
                canvas.width,
                canvas.height,
            )
            if not self.tex:
                raise RuntimeError("could not create the pixel texture: " + self._err())
            self._pixels = (ctypes.c_ubyte * len(canvas.buf)).from_buffer(canvas.buf)

            self.text = TextRenderer(self.ren)
            self.backdrop = StripeBackdrop(self.ren)
            self._cursor_pan = sdl2.SDL_CreateSystemCursor(sdl2.SDL_SYSTEM_CURSOR_SIZEALL)
            self._cursor_hand = sdl2.SDL_CreateSystemCursor(sdl2.SDL_SYSTEM_CURSOR_HAND)

            idx = sdl2.SDL_GetWindowDisplayIndex(self.win)
            mode = sdl2.SDL_DisplayMode()
            if (
                idx >= 0
                and sdl2.SDL_GetCurrentDisplayMode(idx, byref(mode)) == 0
                and mode.refresh_rate
            ):
                self._fps = min(240.0, max(30.0, float(mode.refresh_rate)))

            self.cam = Camera(canvas.width, canvas.height, zoom)
            area_w, area_h = w_pt, h_pt - T.STATUS_BAR_HEIGHT
            self.cam.centre(area_w, area_h)
            _OPEN_VIEWERS += 1
        except BaseException:
            self.close()
            raise

    # -- construction helpers --------------------------------------------

    @staticmethod
    def _initial_size(canvas, zoom: float):
        w_pt = canvas.width * zoom
        h_pt = canvas.height * zoom + T.STATUS_BAR_HEIGHT
        bounds = sdl2.SDL_Rect()
        if sdl2.SDL_GetDisplayUsableBounds(0, byref(bounds)) == 0 and bounds.w > 0:
            max_w = bounds.w * 0.92
            max_h = bounds.h * 0.92
            if w_pt > max_w or h_pt > max_h:
                scale = min(max_w / w_pt, max_h / h_pt)
                zoom = max(1.0, float(int(zoom * scale)))
                w_pt = canvas.width * zoom
                h_pt = canvas.height * zoom + T.STATUS_BAR_HEIGHT
        return zoom, int(round(w_pt)), int(round(h_pt))

    def _err(self) -> str:
        return sdl2.SDL_GetError().decode(errors="replace")

    # -- geometry --------------------------------------------------------

    def _geom(self):
        """(output width px, output height px, points->pixels)."""
        ww, wh = c_int(), c_int()
        sdl2.SDL_GetWindowSize(self.win, byref(ww), byref(wh))
        ow, oh = c_int(), c_int()
        sdl2.SDL_GetRendererOutputSize(self.ren, byref(ow), byref(oh))
        dpi = ow.value / max(1, ww.value)
        forced = os.environ.get("SCREENBOX_DPI")
        if forced:
            try:
                dpi = float(forced)
            except ValueError:
                pass
        # Trust nothing: an unshown window can briefly report a stale size.
        dpi = min(4.0, max(0.5, dpi))
        if abs(dpi - self._dpi) > 1e-9:
            self._dpi = dpi
            if self.text is not None:
                self.text.clear_cache()
        self._ow, self._oh = ow.value, oh.value
        cam = getattr(self, "cam", None)
        if cam is not None:
            cam.set_quantum(1.0 / dpi)
        return ow.value, oh.value, dpi

    def _layout(self, dpi: float):
        """The one place points become physical pixels (see _layout.compute)."""
        return layout.compute(
            self.canvas.width,
            self.canvas.height,
            self.cam.zoom,
            self.cam.ox,
            self.cam.oy,
            self._ow,
            self._oh,
            dpi,
        )

    def _area_pts(self):
        ow, oh, dpi = self._geom()
        bar = round(T.STATUS_BAR_HEIGHT * dpi)
        return ow / dpi, max(1.0, (oh - bar) / dpi), dpi

    # -- per-frame state -------------------------------------------------

    def _step(self, dt: float) -> None:
        self._apply_scroll()
        area_w, area_h, _ = self._area_pts()
        self.cam.update(dt)
        self.cam.clamp(area_w, area_h)

        shift = bool(sdl2.SDL_GetModState() & sdl2.KMOD_SHIFT)
        self.insp_target = 1.0 if shift else 0.0
        if self.insp < self.insp_target:
            self.insp = min(self.insp_target, self.insp + dt / T.INSPECT_IN)
        elif self.insp > self.insp_target:
            self.insp = max(self.insp_target, self.insp - dt / T.INSPECT_OUT)

        # Repaint whenever the view itself moved. During a pan the pixel under
        # the cursor deliberately stays the same, so hover tracking alone never
        # notices the drag — which is why panning used to jump on release only.
        view = (self.cam.ox, self.cam.oy, self.cam.zoom, self.insp)
        if view != self._last_view:
            self._last_view = view
            self._dirty = True

    def _settled(self) -> bool:
        return self.cam.settled and self.insp == self.insp_target

    def _pace(self, student_time: float = 0.0, work: float = 0.0) -> None:
        """Sleep out whatever is left of the display's frame period.

        We ask SDL for vsync, but the Metal backend does not always honour it
        (measured here at 4000+ fps), so we pace ourselves.

        ``student_time`` is how long the student's own loop ran since our last
        return, ``work`` is how long this frame took. Only the remainder is
        slept: a student who writes ``sleep(1/60)`` already spent the frame, and
        adding another full period on top would halve their frame rate.
        """
        remaining = (1.0 / self._fps) - student_time - work - self._sleep_bias
        if remaining > 0.0005:
            # time.sleep, not SDL_Delay: the latter only takes whole
            # milliseconds, and the rounding-up is visible as 57 fps at 60.
            before = time.perf_counter()
            time.sleep(remaining)
            over = (time.perf_counter() - before) - remaining
            # Small sleeps overshoot by a fraction of a millisecond on this
            # machine; learn it and ask for that much less next time.
            self._sleep_bias = min(0.004, self._sleep_bias * 0.8 + over * 0.2)

    # -- drawing ---------------------------------------------------------

    def _zoom_label(self) -> str:
        z = self.cam.zoom
        if abs(z - round(z)) < 0.05:
            return f"{int(round(z))}×"
        return f"{z:.1f}×"

    @staticmethod
    def _backdrop_strength(L, ow: int) -> float:
        """0 when the canvas fills the window, 1 once there is real space around it."""
        gap_w = max(0, ow - L.w)
        gap_h = max(0, L.area_h - L.h)
        if gap_w == 0 and gap_h == 0:
            return 0.0
        frac = max(gap_w / max(1, ow), gap_h / max(1, L.area_h))
        return min(1.0, frac * T.STRIPE_FADE)

    def _hover_colour(self) -> tuple[str, tuple[int, int, int] | None]:
        """How the hovered pixel reads in the status bar, per screen mode."""
        if self.hover is None:
            return "–", None
        value = self.canvas.getpixel(*self.hover)
        mode = self.canvas.mode
        if mode == "mono":
            return ("white", (255, 255, 255)) if value else ("black", (0, 0, 0))
        if mode == "gray":
            return f"{value:>3}", (value, value, value)
        return f"#{value[0]:02X}{value[1]:02X}{value[2]:02X}", value

    def _render(self, present: bool = True) -> None:
        ow, oh, dpi = self._geom()
        L = self._layout(dpi)

        sdl2.SDL_SetRenderDrawColor(self.ren, *T.WINDOW_BG, 255)
        sdl2.SDL_RenderSetClipRect(self.ren, None)
        sdl2.SDL_RenderClear(self.ren)

        sdl2.SDL_UpdateTexture(
            self.tex, None, self._pixels, self.canvas.width * 4
        )

        clip = sdl2.SDL_Rect(0, 0, ow, L.area_h)
        sdl2.SDL_RenderSetClipRect(self.ren, byref(clip))
        self.backdrop.draw(ow, L.area_h, dpi, self._backdrop_strength(L, ow))
        dst = sdl2.SDL_Rect(L.x, L.y, L.w, L.h)
        sdl2.SDL_RenderCopy(self.ren, self.tex, None, byref(dst))

        sdl2.SDL_SetRenderDrawColor(self.ren, *T.HAIRLINE, 255)
        for r in (
            (L.x, L.y - 1, L.w + 2, 1),
            (L.x, L.y + L.h, L.w + 2, 1),
            (L.x - 1, L.y, 1, L.h),
            (L.x + L.w, L.y, 1, L.h),
        ):
            rect = sdl2.SDL_Rect(*r)
            sdl2.SDL_RenderFillRect(self.ren, byref(rect))

        if self.insp > 0.01:
            draw_grid(
                self.ren, L.x, L.y, L.w, L.h, L.scale, _ease(self.insp), dpi,
                self.canvas.width, self.canvas.height,
            )
        if self.hover is not None:
            draw_crosshair(self.ren, L.x, L.y, L.scale, self.hover[0], self.hover[1], dpi)

        sdl2.SDL_RenderSetClipRect(self.ren, None)
        label, rgb = self._hover_colour()
        self._link_rect = draw_status_bar(
            self.ren, self.text, ow, oh, dpi, self.hover, label, rgb,
            self.canvas.width, self.canvas.height, self._zoom_label(), L.bar,
            show_link=self._show_link(), link_hover=self._link_hover,
        )
        if self._link_rect is None:
            self._link_hover = False
        if present:
            sdl2.SDL_RenderPresent(self.ren)
            self._presented_at = time.perf_counter()
        self._dirty = False

    # -- input -----------------------------------------------------------

    def _pump(self) -> bool:
        while sdl2.SDL_PollEvent(byref(self._event)):
            self._handle(self._event)
            if self._closed:
                return False
        return True

    def _handle(self, ev) -> None:
        kind = ev.type
        if kind == sdl2.SDL_QUIT:
            self._closed = True
        elif kind == sdl2.SDL_KEYDOWN:
            sym = ev.key.keysym.sym
            if sym in (sdl2.SDLK_ESCAPE, sdl2.SDLK_q):
                self._closed = True
            elif sym == sdl2.SDLK_f:
                self.fit()
            elif sym == sdl2.SDLK_r:
                self.reset()
        elif kind == sdl2.SDL_MOUSEMOTION:
            self._on_motion(ev.motion.x, ev.motion.y)
        elif kind == sdl2.SDL_MOUSEBUTTONDOWN:
            if ev.button.button == sdl2.SDL_BUTTON_LEFT and self._over_link(
                ev.button.x, ev.button.y
            ):
                self.reset()
                self._link_hover = False
                self._dirty = True
                self._update_cursor()
                return
            space = self._space_down()
            if ev.button.button == sdl2.SDL_BUTTON_MIDDLE or (
                ev.button.button == sdl2.SDL_BUTTON_LEFT and space
            ):
                self._panning = True
                self._pan_anchor = (ev.button.x, ev.button.y)
                self._update_cursor()
            self._update_hover(ev.button.x, ev.button.y)
        elif kind == sdl2.SDL_MOUSEBUTTONUP:
            if ev.button.button in (sdl2.SDL_BUTTON_MIDDLE, sdl2.SDL_BUTTON_LEFT):
                self._panning = False
                self._pan_anchor = None
                self._update_cursor()
        elif kind == sdl2.SDL_MOUSEWHEEL:
            self._on_wheel(ev.wheel)
        elif kind == sdl2.SDL_MULTIGESTURE:
            self._on_pinch(ev.mgesture)
        elif kind == sdl2.SDL_WINDOWEVENT:
            we = ev.window.event
            display_changed = getattr(sdl2, "SDL_WINDOWEVENT_DISPLAY_CHANGED", -1)
            if we in (sdl2.SDL_WINDOWEVENT_SIZE_CHANGED, display_changed):
                self._dirty = True
                self._update_hover(*self._mouse_pts())
            elif we == sdl2.SDL_WINDOWEVENT_EXPOSED:
                self._dirty = True
            elif we == sdl2.SDL_WINDOWEVENT_LEAVE:
                self.hover = None
                self._link_hover = False
                self._dirty = True
                self._update_cursor()

    def _space_down(self) -> bool:
        state = sdl2.SDL_GetKeyboardState(None)
        return bool(state[sdl2.SDL_SCANCODE_SPACE]) if state else False

    def _mouse_pts(self):
        x, y = c_int(), c_int()
        sdl2.SDL_GetMouseState(byref(x), byref(y))
        return x.value, y.value

    def _on_motion(self, x: int, y: int) -> None:
        if self._panning and self._pan_anchor is not None:
            dx = x - self._pan_anchor[0]
            dy = y - self._pan_anchor[1]
            if dx or dy:
                area_w, area_h, _ = self._area_pts()
                self.cam.pan(dx, dy, area_w, area_h)
            self._pan_anchor = (x, y)
        self._update_hover(x, y)

    def _update_hover(self, x_pt: int, y_pt: int) -> None:
        _, _, dpi = self._geom()
        L = self._layout(dpi)
        hover = layout.hit_test(L, x_pt * dpi, y_pt * dpi)
        if hover != self.hover:
            self.hover = hover
            self._dirty = True
        if hover is None:
            over = self._over_link(x_pt, y_pt)
            if over != self._link_hover:
                self._link_hover = over
                self._dirty = True
        self._update_cursor()

    def _over_link(self, x_pt: int, y_pt: int) -> bool:
        rect = self._link_rect
        if rect is None:
            return False
        _, _, dpi = self._geom()
        px, py = x_pt * dpi, y_pt * dpi
        x, y, w, h = rect
        return x <= px < x + w and y <= py < y + h

    def _update_cursor(self) -> None:
        if self._panning:
            kind = "pan"
        elif self._link_hover:
            kind = "hand"
        else:
            kind = "arrow"
        if kind == self._cursor_kind:
            return
        self._cursor_kind = kind
        cursor = {"pan": self._cursor_pan, "hand": self._cursor_hand}.get(kind)
        sdl2.SDL_SetCursor(cursor or sdl2.SDL_GetDefaultCursor())

    def _show_link(self) -> bool:
        """Off the default zoom -> offer the way back."""
        return abs(self.cam.target - self._default_zoom) > 1e-9

    def _apply_scroll(self) -> None:
        """Turn this frame's accumulated scroll into at most one notch of zoom."""
        now = time.perf_counter()

        total = self._wheel
        self._wheel = 0.0
        if total:
            step, discrete = _scroll.normalise(total, now < self._wheel_lock_until)
            if discrete:
                self._wheel_lock_until = now + _scroll.COOLDOWN
            if step:
                self.cam.zoom_at(
                    self._wheel_at[0],
                    self._wheel_at[1],
                    math.exp(step * _scroll.NOTCH_ZOOM),
                    snap_raw=discrete,
                )

        pinch = self._pinch
        self._pinch = 0.0
        if pinch:
            pinch = max(-0.15, min(0.15, pinch))
            self.cam.zoom_at(
                self._pinch_at[0], self._pinch_at[1], math.exp(pinch * 4.0)
            )

    def _on_wheel(self, wheel) -> None:
        _, _, dpi = self._geom()
        bar = round(T.STATUS_BAR_HEIGHT * dpi)
        mx, my = int(wheel.mouseX), int(wheel.mouseY)
        if (mx, my) == (0, 0):
            mx, my = self._mouse_pts()
        if my * dpi >= self._oh - bar:
            return  # not over the canvas
        # preciseY is the trackpad-friendly delta (SDL >= 2.0.18); fall back to
        # the integer notch if a synthetic event only filled in y.
        dy = float(getattr(wheel, "preciseY", 0.0)) or float(wheel.y)
        if dy == 0:
            return
        # Positive dy is a scroll up / away from the user, which is the gesture
        # people expect to mean "closer". The magnitude is device-dependent, so
        # it is summed with the rest of the frame and normalised in _apply_scroll.
        self._wheel += dy
        self._wheel_at = (float(mx), float(my))
        self._update_hover(mx, my)

    def _on_pinch(self, gesture) -> None:
        if gesture.numFingers < 2:
            return
        ow, oh, dpi = self._geom()
        mx = int(float(gesture.x) * ow / dpi)
        my = int(float(gesture.y) * oh / dpi)
        self._pinch += float(gesture.dDist)
        self._pinch_at = (float(mx), float(my))

    # -- public ----------------------------------------------------------

    def fit(self) -> None:
        area_w, area_h, dpi = self._area_pts()
        self.cam.fit(area_w, area_h, dpi)

    def reset(self) -> None:
        area_w, area_h, _ = self._area_pts()
        self.cam.reset(self._default_zoom, area_w, area_h)

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        self._title = str(value)
        if self.win is not None:
            sdl2.SDL_SetWindowTitle(self.win, _text(self._title))

    def refresh(self) -> None:
        """Show what the canvas holds right now, and let the window catch up.

        If the window has been closed — its close button, Cmd+Q, or
        ``Screen.close()`` — this ends the program rather than returning. A
        student's ``while True: ... refresh()`` loop must not keep spinning with
        no window to look at, which is what used to require a force quit.
        """
        if self._closed:
            self.close()
            raise SystemExit(0)

        entry = time.perf_counter()
        student = max(0.0, entry - self._returned_at)
        if not self._pump():
            self.close()
            raise SystemExit(0)

        now = time.perf_counter()
        self._step(min(0.1, max(0.0, now - self._last)))
        self._last = now
        self._render()
        self._pace(student, time.perf_counter() - entry)
        self._returned_at = time.perf_counter()

        deadline = now + 3.0
        while not self._settled() and not self._closed:
            if not self._pump():
                break
            entered = time.perf_counter()
            self._step(min(0.1, max(0.0, entered - self._last)))
            self._last = entered
            self._render()
            self._pace(0.0, time.perf_counter() - entered)
            self._returned_at = time.perf_counter()
            if time.perf_counter() > deadline:
                break

    def wait(self, seconds: float) -> None:
        """Hold the current frame for ``seconds``, keeping the window alive.

        The delay counts from when the frame went up, so ``refresh(); wait(1/60)``
        waits no longer than ``refresh()`` already did; chained waits count from
        the end of the previous one. Movement, zoom and the inspector keep
        working throughout — unlike ``time.sleep()``, which deadlocks the window
        for its whole duration because nothing pumps events.
        """
        if self._closed:
            self.close()
            raise SystemExit(0)

        anchor = max(self._presented_at, self._wait_end)
        deadline = anchor + max(0.0, seconds)
        period = 1.0 / self._fps
        while not self._closed:
            if not self._pump():
                break
            now = time.perf_counter()
            # Step before checking the deadline: input that arrived during the
            # wait must still be applied, even if the wait is already over.
            self._step(min(0.1, max(0.0, now - self._last)))
            self._last = now
            if self._dirty or not self._settled():
                self._render()
            if now >= deadline:
                break
            nap = min(deadline - time.perf_counter(), period)
            if nap > 0.0005:
                time.sleep(nap)

        self._returned_at = time.perf_counter()
        self._wait_end = self._returned_at
        if self._closed:
            self.close()
            raise SystemExit(0)

    def hold(self) -> None:
        """Run the window until the user closes it. Called when the script ends."""
        try:
            while not self._closed:
                if not self._pump():
                    break
                entered = time.perf_counter()
                self._step(min(0.1, max(0.0, entered - self._last)))
                self._last = entered
                if self._dirty or not self._settled():
                    self._render()
                    self._pace(0.0, time.perf_counter() - entered)
                else:
                    if sdl2.SDL_WaitEventTimeout(byref(self._event), 80):
                        self._handle(self._event)
        except KeyboardInterrupt:
            pass
        finally:
            self.close()

    def close(self) -> None:
        global _OPEN_VIEWERS
        if self._destroyed:
            return
        self._destroyed = True
        self._closed = True
        if self.backdrop is not None:
            self.backdrop.close()
            self.backdrop = None
        if self.text is not None:
            self.text.close()
            self.text = None
        if self._pixels is not None:
            self._pixels = None
        if self.tex:
            sdl2.SDL_DestroyTexture(self.tex)
            self.tex = None
        if self._cursor_pan:
            sdl2.SDL_FreeCursor(self._cursor_pan)
            self._cursor_pan = None
        if self._cursor_hand:
            sdl2.SDL_FreeCursor(self._cursor_hand)
            self._cursor_hand = None
        if self.ren:
            sdl2.SDL_DestroyRenderer(self.ren)
            self.ren = None
        if self.win:
            sdl2.SDL_DestroyWindow(self.win)
            self.win = None
        if getattr(self, "_sdl_up", False):
            ttf.TTF_Quit()
            _OPEN_VIEWERS = max(0, _OPEN_VIEWERS - 1)
            if _OPEN_VIEWERS == 0:
                sdl2.SDL_Quit()
            self._sdl_up = False
