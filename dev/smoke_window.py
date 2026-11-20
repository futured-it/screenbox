"""Dev tool: exercise the real window lifecycle without a human clicking.

Checks that a queued SDL_QUIT is noticed by refresh(), that hold() returns
instead of hanging, and that a second render after close() is harmless.
"""

import ctypes
import time

import sdl2

from screenbox import Screen


def quit_event() -> None:
    ev = sdl2.SDL_Event()
    ev.type = sdl2.SDL_QUIT
    sdl2.SDL_PushEvent(ctypes.byref(ev))


screen = Screen(32, 32)
for x in range(32):
    screen.setpixel(x, x, 1)
screen.refresh()
print("first refresh ok")

# A queued QUIT must end the program, not return and leave a loop spinning.
quit_event()
t0 = time.perf_counter()
try:
    screen.refresh()
except SystemExit:
    print(f"refresh with quit exited in {time.perf_counter() - t0:.3f}s")
else:
    raise AssertionError("refresh must not return once the window is closed")
print("viewer closed:", screen._viewer.closed)

# hold() is what atexit calls; it must return at once for a closed viewer.
t0 = time.perf_counter()
screen._viewer.hold()
print(f"hold returned in {time.perf_counter() - t0:.3f}s")

start = time.perf_counter()
try:
    screen.refresh()
except SystemExit:
    print(f"refresh after close exited in {time.perf_counter() - start:.3f}s")
screen.close()
print("clean exit")
