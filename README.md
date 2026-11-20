<sup>**This is a work in progress.** The API isn't stable yet, and the window is not fully tested anywhere except Mac.</sup>

## screenbox

A virtual display for teaching graphics from pixels up.

`Screen` gives you a grid of black and white pixels and exactly four ways to
touch it. No `line()`, no `circle()`, no `fill()` — those are the thing the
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

<!--
## Run it

```sh
uv sync
uv run examples/line.py
```
-->

## The whole API

(as of right now, it's just a few calls, but more will come, colors will be added, and the window will be more fully featured)

| Call | What it does |
|---|---|
| `Screen(width, height, *, title=None, zoom=8, view=True)` | A canvas and a window. `zoom` is points per pixel. |
| `setpixel(x, y, value)` | 0 is black, 1 is white. Out of bounds is clipped, not an error. |
| `clear(value=0)` | Fill everything with one colour. |
| `setframe(rows)` | Replace the whole screen: rows of 0/1, or a flat row-major sequence. |
| `refresh()` | Show it. Blocks until the window has finished animating, and paces to the display. |
| `wait(seconds)` | Hold this frame on screen for a while *without* freezing the window. |
| `getpixel(x, y)` / `frame()` / `to_ascii()` | Read pixels back — for tests, or to print the screen in a terminal. |
| `close()` | Close the window now. |

Coordinates start at (0, 0) in the top-left; x grows right, y grows down.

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
- **Only monochrome for now.** The pixel buffer already stores 8-bit values, so a
  grayscale screen is a later addition rather than a rewrite.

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
