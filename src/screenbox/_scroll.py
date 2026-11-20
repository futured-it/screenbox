"""Turning raw scroll events into zoom steps.

SDL wheel deltas do not share a unit between devices:

* a trackpad reports small fractional deltas (~0.05-1.0) many times a second;
* a mouse with "precise scrolling" reports its delta in *pixels* — often tens
  per notch, in one event, or a short burst of them.

Applying ``exp(delta * k)`` per event therefore zooms a trackpad nicely and
teleports a mouse to the end stop, because ``exp(30 * 0.18)`` is a 220x jump.

So the viewer sums the deltas for each frame and hands the total to
``normalise``, which caps a frame at one notch. A frame carrying many pixels is
a real wheel notch; a frame carrying a few is a trackpad still moving. A burst
that keeps arriving after a notch is the tail of that notch (OS momentum) and is
dropped for a short window.
"""

from __future__ import annotations

NOTCH_ZOOM = 0.12          # exponential zoom per whole notch (~12.7%)
DISCRETE_THRESHOLD = 3.0   # |sum| that means "this came from a wheel, not a trackpad"
COOLDOWN = 0.07            # seconds to ignore the tail of a discrete notch


def normalise(total: float, locked: bool) -> tuple[float, bool]:
    """Frame sum -> (notch fraction, lock the next window).

    ``notch fraction`` is what gets passed to ``exp(fraction * NOTCH_ZOOM)``, so
    it is in units of one physical wheel notch.
    """
    if total == 0.0 or locked:
        return 0.0, False
    if abs(total) >= DISCRETE_THRESHOLD:
        return (1.0 if total > 0 else -1.0), True
    return max(-1.0, min(1.0, total)), False
