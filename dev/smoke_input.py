"""Dev tool: drive the window with synthetic SDL events, so the input path is
tested without a human and without a mouse.

    uv run python dev/smoke_input.py
"""

import ctypes
import time

import sdl2

from screenbox._viewer import Viewer


def push(kind: int) -> sdl2.SDL_Event:
    ev = sdl2.SDL_Event()
    ev.type = kind
    assert sdl2.SDL_PushEvent(ctypes.byref(ev)) >= 0
    return ev


def wheel(x: int, y: int, dy: float) -> None:
    ev = sdl2.SDL_Event()
    ev.type = sdl2.SDL_MOUSEWHEEL
    ev.wheel.y = int(dy) if dy else 0
    ev.wheel.preciseY = dy
    ev.wheel.mouseX = x
    ev.wheel.mouseY = y
    assert sdl2.SDL_PushEvent(ctypes.byref(ev)) >= 0


def motion(x: int, y: int, dx: int = 0, dy: int = 0) -> None:
    ev = sdl2.SDL_Event()
    ev.type = sdl2.SDL_MOUSEMOTION
    ev.motion.x, ev.motion.y = x, y
    ev.motion.xrel, ev.motion.yrel = dx, dy
    assert sdl2.SDL_PushEvent(ctypes.byref(ev)) >= 0


def button(kind: int, x: int, y: int, which: int) -> None:
    ev = sdl2.SDL_Event()
    ev.type = kind
    ev.button.x, ev.button.y = x, y
    ev.button.button = which
    assert sdl2.SDL_PushEvent(ctypes.byref(ev)) >= 0


def key(sym: int) -> None:
    ev = sdl2.SDL_Event()
    ev.type = sdl2.SDL_KEYDOWN
    ev.key.keysym.sym = sym
    assert sdl2.SDL_PushEvent(ctypes.byref(ev)) >= 0


viewer = Viewer(__import__("screenbox._canvas", fromlist=["Canvas"]).Canvas(64, 64), "input probe")
print("start zoom:", viewer.cam.zoom)

wheel(256, 256, 1.0)
viewer.refresh()
print("after wheel in:", round(viewer.cam.zoom, 2))
assert viewer.cam.zoom > 8.0

wheel(256, 256, -1.0)
viewer.refresh()
print("after wheel out:", round(viewer.cam.zoom, 2))
assert viewer.cam.zoom < 12.0

motion(300, 220)
viewer.refresh()
print("hover:", viewer.hover)
assert viewer.hover is not None

wheel(256, 545, 1.0)   # over the status bar: must be ignored
before = viewer.cam.zoom
viewer.refresh()
assert viewer.cam.zoom == before, "wheel over the status bar zoomed"
print("wheel over status bar ignored: ok")

key(sdl2.SDLK_f)
viewer.refresh()
print("after F (fit):", round(viewer.cam.zoom, 2))
assert viewer.cam.zoom <= 8.0

key(sdl2.SDLK_r)
viewer.refresh()
print("after R (reset):", round(viewer.cam.zoom, 2))
assert viewer.cam.zoom == 8.0

# The reset link: appears off-default, hovers, and clicks back to default.
wheel(256, 256, 3.0)
viewer.refresh()
assert viewer._link_rect, "reset link should appear when the zoom is off default"
lx, ly, lw, lh = viewer._link_rect
cx, cy = int((lx + lw // 2) / viewer._dpi), int((ly + lh // 2) / viewer._dpi)
motion(cx, cy)
viewer.refresh()
assert viewer._link_hover, "link should light up under the pointer"
assert viewer._cursor_kind == "hand", viewer._cursor_kind
print("reset link at", viewer._link_rect, "-> hover ok")
button(sdl2.SDL_MOUSEBUTTONDOWN, cx, cy, sdl2.SDL_BUTTON_LEFT)
viewer.refresh()
assert viewer.cam.target == viewer._default_zoom, viewer.cam.target
assert viewer._link_rect is None, "link should disappear at the default zoom"
print("click resets to", viewer.cam.target)
button(sdl2.SDL_MOUSEBUTTONUP, cx, cy, sdl2.SDL_BUTTON_LEFT)

# Pan with the middle button.
button(sdl2.SDL_MOUSEBUTTONDOWN, 300, 300, sdl2.SDL_BUTTON_MIDDLE)
motion(260, 280, -40, -20)
button(sdl2.SDL_MOUSEBUTTONUP, 260, 280, sdl2.SDL_BUTTON_MIDDLE)
viewer.refresh()
print("pan ok")

# The idle loop that hold() runs must repaint *during* a drag, not just after.
renders = [0]
_orig_render = viewer._render


def counting_render(present=True):
    renders[0] += 1
    return _orig_render(present)


viewer._render = counting_render
area = viewer._area_pts()
viewer.cam.reset(16.0, area[0], area[1])
button(sdl2.SDL_MOUSEBUTTONDOWN, 300, 300, sdl2.SDL_BUTTON_MIDDLE)
viewer._pump()
viewer._step(1 / 60)
viewer._render(present=False)
renders[0] = 0
for i in range(5):
    motion(300 - 15 * (i + 1), 300, -15, 0)
    viewer._pump()
    viewer._step(1 / 60)
    if viewer._dirty or not viewer._settled():
        viewer._render(present=False)
button(sdl2.SDL_MOUSEBUTTONUP, 225, 300, sdl2.SDL_BUTTON_MIDDLE)
assert renders[0] >= 5, f"panning only repainted {renders[0]} times for 5 motions"
print(f"idle-loop pan repaints: {renders[0]} for 5 motions")
viewer._render = _orig_render

push(sdl2.SDL_QUIT)
t0 = time.perf_counter()
try:
    viewer.refresh()
except SystemExit:
    print(
        f"closing the window ended the program in "
        f"{(time.perf_counter() - t0) * 1000:.1f} ms"
    )
else:
    raise AssertionError("a closed window must end the program, not return")
assert viewer.closed
viewer.close()
print("all input checks passed")
