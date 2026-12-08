## screenbox

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![MIT License](https://img.shields.io/badge/license-MIT-blue)

A virtual display for teaching graphics from pixels up.

`Screen` gives you a grid of pixels — one bit each, 256 greys, or full colour —
and exactly four ways to touch it. No `line()`, no `circle()`, no `fill()` — those are the thing the
student is supposed to build, with linear interpolation and the circle equation.

```python
from screenbox import Screen

screen = Screen(width=64, height=64)

for x in range(64):
    y = int(0.5 * x + 10)
    screen.setpixel(x, y, 1)
screen.refresh()
```

The window scales the canvas up with hard pixel edges, tells you which pixel the
cursor is over, zooms to the cursor when you scroll, and turns into a pixel
inspector while you hold Shift.

## Install

`screenbox` isn't on PyPI yet, so it comes straight from GitHub. In a project
managed by uv (and with Python 3.11+):

```sh
uv add "screenbox @ git+https://github.com/futured-it/screenbox.git"
```

That adds `screenbox` to your dependencies and records where it should come
from, so uv doesn't go looking for it on PyPI:

```toml
[project]
dependencies = [
    "screenbox",
]

[tool.uv.sources]
screenbox = { git = "https://github.com/futured-it/screenbox.git" }
```

Keep both halves. pip would happily accept a `screenbox @ git+…` URL in
`dependencies`, but uv moves the URL into `[tool.uv.sources]` and leaves a plain
name behind.

### Pin it

Without a ref, the install tracks the default branch. `uv sync` stays on the
commit recorded in `uv.lock`, so nothing moves under you until you ask:

```sh
uv lock --upgrade-package screenbox   # move to the newest commit on the branch
```

To pin a tag or a commit instead — the safest thing for a course, so everyone
gets the same build:

```sh
uv add "screenbox @ git+https://github.com/futured-it/screenbox.git@<tag-or-commit>"
```

which writes a `rev = "…"` into `[tool.uv.sources]`.

### Other ways in

```sh
# a one-off script, without creating a project
uv run --with "screenbox @ git+https://github.com/futured-it/screenbox.git" sketch.py

# a project you don't manage with uv, or a plain venv
uv pip install "screenbox @ git+https://github.com/futured-it/screenbox.git"
pip install "screenbox @ git+https://github.com/futured-it/screenbox.git"
```

All of these need `git` on your `PATH` — uv shells out to it to fetch the repo.

<!--
## Run it

```sh
uv sync
uv run examples/line.py
```
-->

## The whole API

(a handful of calls on purpose: shapes are the homework, not the API)

| Call | What it does |
|---|---|
| `Screen(width, height, *, mode="mono", title=None, zoom=8, view=True)` | A canvas and a window. `mode` is `"mono"`, `"gray"` or `"rgb"`; `zoom` is points per pixel. |
| `setpixel(x, y, value)` | 0/1 for mono, 0–255 for gray, `(r, g, b)` or `0xRRGGBB` for rgb. Out of bounds is clipped, not an error. |
| `clear(value=0)` | Fill everything with one value. |
| `setframe(list)` / `setframe(bytearray)` | Replace the whole screen: `columns[x][y]`, or flat row-major bytes. |
| `refresh()` | Show it. Blocks until the window has finished animating, and paces to the display. |
| `wait(seconds)` | Hold this frame on screen for a while *without* freezing the window. |
| `save(path, scale=1)` | Write the screen to a PNG. `scale` blows it up with hard edges. |
| `getpixel(x, y)` / `frame()` / `to_ascii()` | Read pixels back — `frame[x][y]` — or print the screen in a terminal. |
| `close()` | Close the window now. |

Coordinates start at (0, 0) in the top-left; x grows right, y grows down.

## Colour

`mode="gray"` is 0–255 per pixel, `mode="rgb"` is three numbers. That is the only
difference — the window, the zoom, the inspector and the readback are identical.

```python
screen = Screen(96, 96, mode="gray")
for y in range(96):
    for x in range(96):
        screen.setpixel(x, y, int(255 * x / 95))
screen.refresh()
```

Values are clamped rather than rejected: `300` on a gray screen is white, not a
crash. `gray` and `rgb` screens print as a density ramp, so `to_ascii()` still
works for checking a frame with no window.

## Saving to PNG

```python
screen.save("drawing")        # -> drawing.png, exactly 64x64
screen.save("poster", 8)      # -> poster.png, 512x512, hard edges
```

Saving writes the canvas, not the window: the real pixels, so the file can be
compared against a known-good answer. No image library is involved; the PNG
writer is part of the package.

## Reading images ✨

`read_image` reads a PNG or JPEG in either of the two shapes the rest of the
library speaks:

```python
width, height, columns = read_image("img.png", list=True)
  # gives columns[x][y]                          (r, g, b) — same order as setpixel(x, y)

width, height, pixels = read_image("img.png")
  # gives pixels[(y * width + x) * 3]            three bytes per pixel, row by row
```

The columns form is the readable one, so it is what you want while writing the
maths:

```python
from screenbox import Screen, read_image

width, height, columns = read_image("img.png", list=True)
for x in range(width):
    for y in range(height):
        r, g, b = columns[x][y]
        v = (r * 2126 + g * 7152 + b * 722) // 10000
        columns[x][y] = (v, v, v)

screen = Screen(width, height, mode="rgb")
screen.setframe(columns)
screen.refresh()
```

The bytes form is the cheap one, and therefore the default: 36 MB instead of
about 1gb for a phone photo lol, and 0.4 ms instead of 78 ms to put a 640x360
frame on screen.

```python
width, height, pixels = read_image("img.png")
for i in range(0, len(pixels), 3):
    r, g, b = pixels[i], pixels[i + 1], pixels[i + 2]
    v = (r * 2126 + g * 7152 + b * 722) // 10000
    pixels[i] = pixels[i + 1] = pixels[i + 2] = v
screen.setframe(pixels)
```

Nothing is scaled or cropped: the picture arrives at its own size. A phone photo
would make a window to match, so shrinking one is the natural first exercise —
every Nth pixel, or averaging blocks of them. `examples/photo.py` does greyscale
and a threshold.

## The window

| Input | Action |
|---|---|
| scroll / pinch | zoom around the cursor |
| middle-drag, or space-drag | pan |
| hold Shift | inspector: grey edges between pixels, so you can see each one |
| `F` | fit the whole canvas to the window |
| `R`, or click **Return to default** | back to the zoom it opened at, centred |
| `Esc` / `Q` / close button | quit |

The status bar offers **Return to default** in blue whenever the zoom is off
the default, and disappears once you are back.

When the canvas is smaller than the window, the space around it becomes a
hatched grey backdrop, so the canvas reads as a surface with edges.

Three things worth knowing:

- **The window stays open after your script ends**, until you close it. That is
  why the snippet above works even though nothing keeps it alive.
- **Closing the window ends your program.** Once it is gone, `refresh()` raises
  `SystemExit` instead of quietly returning, so a `while True:` animation loop
  stops rather than spinning with nowhere to draw. `Cmd+Q`, the close button and
  `Esc` / `Q` all take the same path.
- **`refresh()` returns after the window has caught up**, so you never see a
  half-zoomed frame. If your own loop is slow, your animation is slow — the
  window's own animation is not.
- **Don't call `time.sleep()` in your loop.** `refresh()` already waits for the
  display, so `draw(); refresh()` runs at 60 fps on its own; adding
  `sleep(1/60)` pushes it down to ~55. And a `sleep()` longer than a few
  milliseconds freezes the window — nothing pumps events, so zoom, the crosshair
  and the inspector all go dead until it returns. When you actually want to hold
  a frame (say, to show each step of an algorithm), use `screen.wait(0.4)`.

## Notes

- **Retina.** The window renders at physical pixel resolution, so an 8-point
  pixel is 16 hard-edged pixels on a Retina display and text stays sharp.
- **Headless.** `Screen(..., view=False)` (or `SCREENBOX_HEADLESS=1`) gives you a
  screen with no window lol. Useful for tests, and `screen.to_ascii()`.
- **One mode per screen.** `mode` is fixed when you construct the screen; the
  window chrome, the inspector and the scaling don't care which one you picked.

## Development

```sh
uv run pytest                       # canvas, layout, camera, facade
uv run python dev/probe.py out/     # render the UI to PNGs
uv run python dev/smoke_window.py   # window lifecycle without a human clicking
```

<!-- `SPEC.md` records the behavioural decisions: frame pacing, the point-to-pixel
transform, the inspector animation, and what `refresh()` promises, but it's not ready yet. -->

Sincere respect to JetBrains Mono for the [free license](https://www.jetbrains.com/community/opensource/#support) to use their font in this project.

<!-- todo: Add mentions of other projects with similar goals  -->

<sup>Remember that API could change at any time, as of right now.</sup>
